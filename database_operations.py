"""
Database operations module for material property data.

This module handles all database operations including schema creation,
batch inserts, and query execution with transaction management.
"""

import sqlite3
import logging
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('database.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Database configuration
DB_NAME = "materials.db"
BATCH_SIZE = 100  # Number of records to insert per batch


class MaterialDatabase:
    """
    Database manager for material property data.
    
    Handles schema creation, batch operations, and query execution.
    """
    
    def __init__(self, db_path: str = DB_NAME):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.conn = None
        self._connect()
        self._create_schema()
    
    def _connect(self) -> None:
        """Establish database connection."""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row  # Enable column access by name
            logger.info(f"Connected to database: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database: {e}")
            raise
    
    def _create_schema(self) -> None:
        """Create database schema from schema.sql file."""
        schema_file = Path("schema.sql")
        
        if schema_file.exists():
            with open(schema_file, 'r') as f:
                schema_sql = f.read()
            
            try:
                cursor = self.conn.cursor()
                cursor.executescript(schema_sql)
                self.conn.commit()
                logger.info("Database schema created successfully")
            except sqlite3.Error as e:
                logger.error(f"Error creating schema: {e}")
                raise
        else:
            logger.warning("schema.sql not found, using default schema")
            self._create_default_schema()
    
    def _create_default_schema(self) -> None:
        """Create default schema if schema.sql is not available."""
        cursor = self.conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                chemical_formula TEXT,
                cas_number TEXT,
                source_url TEXT NOT NULL,
                collection_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                validation_status TEXT DEFAULT 'pending',
                UNIQUE(name, chemical_formula)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS properties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                material_id INTEGER NOT NULL,
                property_name TEXT NOT NULL,
                property_value REAL,
                property_unit TEXT,
                property_value_text TEXT,
                FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE,
                UNIQUE(material_id, property_name)
            )
        """)
        
        # Create indexes
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_materials_name ON materials(name)",
            "CREATE INDEX IF NOT EXISTS idx_materials_formula ON materials(chemical_formula)",
            "CREATE INDEX IF NOT EXISTS idx_materials_validation ON materials(validation_status)",
            "CREATE INDEX IF NOT EXISTS idx_properties_material_id ON properties(material_id)",
            "CREATE INDEX IF NOT EXISTS idx_properties_name ON properties(property_name)",
            "CREATE INDEX IF NOT EXISTS idx_properties_value ON properties(property_value)",
        ]
        
        for index_sql in indexes:
            cursor.execute(index_sql)
        
        self.conn.commit()
        logger.info("Default schema created")
    
    @contextmanager
    def transaction(self):
        """
        Context manager for database transactions.
        
        Usage:
            with db.transaction():
                # database operations
        """
        try:
            yield self.conn
            self.conn.commit()
            logger.debug("Transaction committed")
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Transaction rolled back: {e}")
            raise
    
    def insert_material(
        self,
        name: str,
        chemical_formula: Optional[str] = None,
        cas_number: Optional[str] = None,
        source_url: str = "",
        validation_status: str = "pending"
    ) -> int:
        """
        Insert a single material record.
        
        Args:
            name: Material name
            chemical_formula: Chemical formula
            cas_number: CAS registry number
            source_url: Source URL
            validation_status: Validation status
            
        Returns:
            ID of inserted material
        """
        cursor = self.conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR IGNORE INTO materials 
                (name, chemical_formula, cas_number, source_url, validation_status)
                VALUES (?, ?, ?, ?, ?)
            """, (name, chemical_formula, cas_number, source_url, validation_status))
            
            # Get the material ID
            if cursor.rowcount == 0:
                # Material already exists, get its ID
                cursor.execute("""
                    SELECT id FROM materials 
                    WHERE name = ? AND chemical_formula = ?
                """, (name, chemical_formula))
                result = cursor.fetchone()
                material_id = result[0] if result else None
            else:
                material_id = cursor.lastrowid
            
            self.conn.commit()
            return material_id
            
        except sqlite3.Error as e:
            logger.error(f"Error inserting material: {e}")
            self.conn.rollback()
            raise
    
    def insert_property(
        self,
        material_id: int,
        property_name: str,
        property_value: Optional[float] = None,
        property_unit: Optional[str] = None,
        property_value_text: Optional[str] = None
    ) -> None:
        """
        Insert a single property record.
        
        Args:
            material_id: Material ID
            property_name: Property name
            property_value: Numeric property value
            property_unit: Property unit
            property_value_text: Text property value
        """
        cursor = self.conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO properties
                (material_id, property_name, property_value, property_unit, property_value_text)
                VALUES (?, ?, ?, ?, ?)
            """, (material_id, property_name, property_value, property_unit, property_value_text))
            
            self.conn.commit()
            
        except sqlite3.Error as e:
            logger.error(f"Error inserting property: {e}")
            self.conn.rollback()
            raise
    
    def batch_insert_materials(
        self,
        materials: List[Dict[str, Any]],
        batch_size: int = BATCH_SIZE
    ) -> int:
        """
        Insert multiple materials in batches with transaction management.
        
        Args:
            materials: List of material dictionaries
            batch_size: Number of records per batch
            
        Returns:
            Number of materials inserted
        """
        cursor = self.conn.cursor()
        inserted_count = 0
        
        try:
            with self.transaction():
                for i in range(0, len(materials), batch_size):
                    batch = materials[i:i + batch_size]
                    material_data = [
                        (
                            m.get('name'),
                            m.get('chemical_formula'),
                            m.get('cas_number'),
                            m.get('source_url', ''),
                            m.get('validation_status', 'pending')
                        )
                        for m in batch
                    ]
                    
                    cursor.executemany("""
                        INSERT OR IGNORE INTO materials
                        (name, chemical_formula, cas_number, source_url, validation_status)
                        VALUES (?, ?, ?, ?, ?)
                    """, material_data)
                    
                    inserted_count += cursor.rowcount
                    logger.info(f"Inserted batch {i // batch_size + 1}: {cursor.rowcount} materials")
        
        except sqlite3.Error as e:
            logger.error(f"Error in batch insert: {e}")
            raise
        
        logger.info(f"Batch insert complete: {inserted_count} materials inserted")
        return inserted_count
    
    def batch_insert_properties(
        self,
        properties: List[Dict[str, Any]],
        batch_size: int = BATCH_SIZE
    ) -> int:
        """
        Insert multiple properties in batches.
        
        Args:
            properties: List of property dictionaries
            batch_size: Number of records per batch
            
        Returns:
            Number of properties inserted
        """
        cursor = self.conn.cursor()
        inserted_count = 0
        
        try:
            with self.transaction():
                for i in range(0, len(properties), batch_size):
                    batch = properties[i:i + batch_size]
                    property_data = [
                        (
                            p.get('material_id'),
                            p.get('property_name'),
                            p.get('property_value'),
                            p.get('property_unit'),
                            p.get('property_value_text')
                        )
                        for p in batch
                    ]
                    
                    cursor.executemany("""
                        INSERT OR REPLACE INTO properties
                        (material_id, property_name, property_value, property_unit, property_value_text)
                        VALUES (?, ?, ?, ?, ?)
                    """, property_data)
                    
                    inserted_count += cursor.rowcount
                    logger.info(f"Inserted property batch {i // batch_size + 1}: {cursor.rowcount} properties")
        
        except sqlite3.Error as e:
            logger.error(f"Error in batch property insert: {e}")
            raise
        
        logger.info(f"Batch property insert complete: {inserted_count} properties inserted")
        return inserted_count
    
    def load_from_csv(
        self,
        csv_file: str,
        validation_status: str = "pending"
    ) -> Tuple[int, int]:
        """
        Load material data from CSV file into database.
        
        Args:
            csv_file: Path to CSV file
            validation_status: Validation status to assign
            
        Returns:
            Tuple of (materials_count, properties_count)
        """
        if not Path(csv_file).exists():
            logger.error(f"CSV file not found: {csv_file}")
            return 0, 0
        
        logger.info(f"Loading data from {csv_file}")
        df = pd.read_csv(csv_file)
        
        materials = []
        properties = []
        
        # Get material IDs mapping
        material_id_map = {}
        
        for idx, row in df.iterrows():
            name = str(row.get('name', '')).strip()
            if not name:
                continue
            
            chemical_formula = row.get('chemical_formula')
            if pd.notna(chemical_formula):
                chemical_formula = str(chemical_formula).strip()
            else:
                chemical_formula = None
            
            cas_number = row.get('cas_number')
            if pd.notna(cas_number):
                cas_number = str(cas_number).strip()
            else:
                cas_number = None
            
            source_url = row.get('source_url', '')
            if pd.isna(source_url):
                source_url = ''
            
            # Use validation_status from row if available
            status = row.get('validation_status', validation_status)
            if pd.isna(status):
                status = validation_status
            
            # Create material entry
            material_key = (name, chemical_formula)
            if material_key not in material_id_map:
                materials.append({
                    'name': name,
                    'chemical_formula': chemical_formula,
                    'cas_number': cas_number,
                    'source_url': source_url,
                    'validation_status': status
                })
                material_id_map[material_key] = len(materials)  # Temporary ID
        
        # Insert materials and get real IDs
        material_count = self.batch_insert_materials(materials)
        
        # Now get actual material IDs from database
        cursor = self.conn.cursor()
        for material in materials:
            cursor.execute("""
                SELECT id FROM materials
                WHERE name = ? AND chemical_formula = ?
            """, (material['name'], material['chemical_formula']))
            result = cursor.fetchone()
            if result:
                material_id_map[(material['name'], material['chemical_formula'])] = result[0]
        
        # Collect properties
        property_columns = ['density', 'melting_point', 'boiling_point', 'molecular_weight']
        
        for idx, row in df.iterrows():
            name = str(row.get('name', '')).strip()
            if not name:
                continue
            
            chemical_formula = row.get('chemical_formula')
            if pd.notna(chemical_formula):
                chemical_formula = str(chemical_formula).strip()
            else:
                chemical_formula = None
            
            material_key = (name, chemical_formula)
            material_id = material_id_map.get(material_key)
            
            if not material_id:
                continue
            
            for prop_name in property_columns:
                if prop_name in df.columns:
                    value = row.get(prop_name)
                    if pd.notna(value) and value != '':
                        try:
                            num_value = float(value)
                            properties.append({
                                'material_id': material_id,
                                'property_name': prop_name,
                                'property_value': num_value,
                                'property_unit': None,
                                'property_value_text': None
                            })
                        except (ValueError, TypeError):
                            pass
        
        property_count = self.batch_insert_properties(properties)
        
        logger.info(f"Loaded {material_count} materials and {property_count} properties")
        return material_count, property_count
    
    def execute_query(self, query: str, params: Optional[Tuple] = None) -> List[Dict]:
        """
        Execute a SELECT query and return results as list of dictionaries.
        
        Args:
            query: SQL query string
            params: Query parameters
            
        Returns:
            List of result dictionaries
        """
        cursor = self.conn.cursor()
        
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            columns = [description[0] for description in cursor.description]
            results = []
            
            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))
            
            return results
            
        except sqlite3.Error as e:
            logger.error(f"Error executing query: {e}")
            raise
    
    def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


def main():
    """Main function to load data into database."""
    csv_file = "data/cleaned_data.csv"
    
    if not Path(csv_file).exists():
        logger.error(f"Cleaned data file not found: {csv_file}")
        logger.info("Please run validator.py first to generate cleaned_data.csv")
        return
    
    with MaterialDatabase() as db:
        material_count, property_count = db.load_from_csv(csv_file)
        
        print(f"\nDatabase loading complete!")
        print(f"  Materials loaded: {material_count}")
        print(f"  Properties loaded: {property_count}")
        
        # Verify data
        total_materials = db.execute_query("SELECT COUNT(*) as count FROM materials")[0]['count']
        total_properties = db.execute_query("SELECT COUNT(*) as count FROM properties")[0]['count']
        
        print(f"\nDatabase statistics:")
        print(f"  Total materials in database: {total_materials}")
        print(f"  Total properties in database: {total_properties}")


if __name__ == "__main__":
    main()

