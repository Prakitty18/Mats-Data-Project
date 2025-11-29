-- Database schema for scientific material properties
-- SQLite database schema

-- Materials table: stores basic material information
CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    chemical_formula TEXT,
    cas_number TEXT,
    source_url TEXT NOT NULL,
    collection_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    validation_status TEXT DEFAULT 'pending',
    UNIQUE(name, chemical_formula)
);

-- Properties table: stores material properties in normalized structure
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id INTEGER NOT NULL,
    property_name TEXT NOT NULL,
    property_value REAL,
    property_unit TEXT,
    property_value_text TEXT,
    FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE,
    UNIQUE(material_id, property_name)
);

-- Indexes for performance optimization
CREATE INDEX IF NOT EXISTS idx_materials_name ON materials(name);
CREATE INDEX IF NOT EXISTS idx_materials_formula ON materials(chemical_formula);
CREATE INDEX IF NOT EXISTS idx_materials_validation ON materials(validation_status);
CREATE INDEX IF NOT EXISTS idx_properties_material_id ON properties(material_id);
CREATE INDEX IF NOT EXISTS idx_properties_name ON properties(property_name);
CREATE INDEX IF NOT EXISTS idx_properties_value ON properties(property_value);

