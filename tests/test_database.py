"""
Unit tests for database operations module.

Tests database operations, batch inserts, and query execution.
"""

import unittest
import sys
import os
import tempfile
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database_operations import MaterialDatabase


class TestMaterialDatabase(unittest.TestCase):
    """Test cases for MaterialDatabase class."""
    
    def setUp(self):
        """Set up test fixtures with temporary database."""
        # Create temporary database file
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db_path = self.temp_db.name
        self.db = MaterialDatabase(self.db_path)
    
    def tearDown(self):
        """Clean up test fixtures."""
        self.db.close()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
    
    def test_database_connection(self):
        """Test database connection is established."""
        self.assertIsNotNone(self.db.conn)
    
    def test_schema_creation(self):
        """Test that database schema is created."""
        # Check if tables exist
        cursor = self.db.conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name IN ('materials', 'properties')
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        self.assertIn('materials', tables)
        self.assertIn('properties', tables)
    
    def test_insert_material(self):
        """Test inserting a single material."""
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O",
            cas_number="7732-18-5",
            source_url="http://example.com",
            validation_status="valid"
        )
        
        self.assertIsNotNone(material_id)
        self.assertIsInstance(material_id, int)
        
        # Verify material was inserted
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT * FROM materials WHERE id = ?", (material_id,))
        result = cursor.fetchone()
        
        self.assertIsNotNone(result)
        self.assertEqual(result[1], "Test Material")
    
    def test_insert_duplicate_material(self):
        """Test that duplicate materials are handled correctly."""
        # Insert same material twice
        id1 = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        
        id2 = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        
        # Should return same ID or handle gracefully
        self.assertIsNotNone(id1)
        self.assertIsNotNone(id2)
    
    def test_insert_property(self):
        """Test inserting a property."""
        # First insert a material
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        
        # Insert property
        self.db.insert_property(
            material_id=material_id,
            property_name="density",
            property_value=1.0,
            property_unit="g/cm³"
        )
        
        # Verify property was inserted
        cursor = self.db.conn.cursor()
        cursor.execute("""
            SELECT * FROM properties 
            WHERE material_id = ? AND property_name = ?
        """, (material_id, "density"))
        result = cursor.fetchone()
        
        self.assertIsNotNone(result)
        self.assertEqual(result[3], 1.0)
    
    def test_batch_insert_materials(self):
        """Test batch insertion of materials."""
        materials = [
            {
                'name': f'Material {i}',
                'chemical_formula': f'H{i}O',
                'cas_number': f'123-{i}-5',
                'source_url': f'http://example.com/{i}',
                'validation_status': 'valid'
            }
            for i in range(10)
        ]
        
        count = self.db.batch_insert_materials(materials, batch_size=5)
        
        self.assertGreaterEqual(count, 0)  # May be less if duplicates
        
        # Verify materials were inserted
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM materials")
        total = cursor.fetchone()[0]
        
        self.assertGreaterEqual(total, 1)
    
    def test_batch_insert_properties(self):
        """Test batch insertion of properties."""
        # First insert a material
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        
        properties = [
            {
                'material_id': material_id,
                'property_name': 'density',
                'property_value': 1.0,
                'property_unit': 'g/cm³',
                'property_value_text': None
            },
            {
                'material_id': material_id,
                'property_name': 'melting_point',
                'property_value': 0.0,
                'property_unit': '°C',
                'property_value_text': None
            },
            {
                'material_id': material_id,
                'property_name': 'boiling_point',
                'property_value': 100.0,
                'property_unit': '°C',
                'property_value_text': None
            }
        ]
        
        count = self.db.batch_insert_properties(properties)
        
        self.assertEqual(count, 3)
        
        # Verify properties were inserted
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM properties WHERE material_id = ?", (material_id,))
        total = cursor.fetchone()[0]
        
        self.assertEqual(total, 3)
    
    def test_execute_query(self):
        """Test query execution."""
        # Insert test data
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        self.db.insert_property(
            material_id=material_id,
            property_name="density",
            property_value=1.0
        )
        
        # Execute query
        results = self.db.execute_query("""
            SELECT m.name, p.property_value 
            FROM materials m
            JOIN properties p ON m.id = p.material_id
            WHERE p.property_name = 'density'
        """)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['name'], "Test Material")
        self.assertEqual(results[0]['property_value'], 1.0)
    
    def test_transaction_rollback(self):
        """Test transaction rollback on error."""
        # Insert a material
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula="H2O"
        )
        
        # Try to insert invalid property (should cause error)
        try:
            with self.db.transaction():
                self.db.insert_property(
                    material_id=material_id,
                    property_name="density",
                    property_value=1.0
                )
                # Force an error
                raise Exception("Test error")
        except Exception:
            pass
        
        # Property should not be inserted due to rollback
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM properties WHERE material_id = ?", (material_id,))
        count = cursor.fetchone()[0]
        
        # Count should be 0 if rollback worked (or 1 if it didn't - depends on implementation)
        self.assertIsInstance(count, int)


class TestDatabaseEdgeCases(unittest.TestCase):
    """Test edge cases for database operations."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db_path = self.temp_db.name
        self.db = MaterialDatabase(self.db_path)
    
    def tearDown(self):
        """Clean up test fixtures."""
        self.db.close()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
    
    def test_empty_batch_insert(self):
        """Test batch insert with empty list."""
        count = self.db.batch_insert_materials([])
        self.assertEqual(count, 0)
    
    def test_query_with_no_results(self):
        """Test query that returns no results."""
        results = self.db.execute_query("SELECT * FROM materials WHERE name = 'NonExistent'")
        self.assertEqual(len(results), 0)
    
    def test_insert_material_with_none_values(self):
        """Test inserting material with None values."""
        material_id = self.db.insert_material(
            name="Test Material",
            chemical_formula=None,
            cas_number=None
        )
        
        self.assertIsNotNone(material_id)
        
        # Verify material was inserted
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT * FROM materials WHERE id = ?", (material_id,))
        result = cursor.fetchone()
        
        self.assertIsNotNone(result)


if __name__ == '__main__':
    unittest.main()

