# Example Database Queries

This document contains 5 example queries demonstrating various database operations on the material properties database.

## Query 1: Property-Based Filtering
**Find materials with density greater than 5 g/cm³**

```sql
SELECT 
    m.name,
    m.chemical_formula,
    p.property_value as density
FROM materials m
JOIN properties p ON m.id = p.material_id
WHERE p.property_name = 'density'
  AND p.property_value > 5.0
ORDER BY p.property_value DESC;
```

**Explanation**: This query filters materials based on a specific property value (density > 5 g/cm³) by joining the materials and properties tables. Results are sorted by density in descending order.

---

## Query 2: Statistical Aggregation
**Calculate average melting point by validation status**

```sql
SELECT 
    m.validation_status,
    COUNT(DISTINCT m.id) as material_count,
    AVG(p.property_value) as avg_melting_point,
    MIN(p.property_value) as min_melting_point,
    MAX(p.property_value) as max_melting_point,
    STDDEV(p.property_value) as stddev_melting_point
FROM materials m
JOIN properties p ON m.id = p.material_id
WHERE p.property_name = 'melting_point'
  AND p.property_value IS NOT NULL
GROUP BY m.validation_status
ORDER BY avg_melting_point DESC;
```

**Explanation**: This query performs statistical aggregation (average, min, max, standard deviation) on melting point values, grouped by validation status. It demonstrates GROUP BY and aggregate functions.

---

## Query 3: Sorting and Limiting Results
**Get top 10 materials with highest molecular weight**

```sql
SELECT 
    m.name,
    m.chemical_formula,
    p.property_value as molecular_weight
FROM materials m
JOIN properties p ON m.id = p.material_id
WHERE p.property_name = 'molecular_weight'
  AND p.property_value IS NOT NULL
ORDER BY p.property_value DESC
LIMIT 10;
```

**Explanation**: This query demonstrates sorting results in descending order and limiting the output to the top 10 records. Useful for finding materials with extreme property values.

---

## Query 4: Multi-Table Join with Complex WHERE Clause
**Find materials with both high density (>3 g/cm³) and high boiling point (>200°C)**

```sql
SELECT 
    m.name,
    m.chemical_formula,
    m.cas_number,
    d.property_value as density,
    bp.property_value as boiling_point
FROM materials m
JOIN properties d ON m.id = d.material_id AND d.property_name = 'density'
JOIN properties bp ON m.id = bp.material_id AND bp.property_name = 'boiling_point'
WHERE d.property_value > 3.0
  AND bp.property_value > 200.0
  AND d.property_value IS NOT NULL
  AND bp.property_value IS NOT NULL
ORDER BY d.property_value DESC, bp.property_value DESC;
```

**Explanation**: This query demonstrates a complex multi-table join where we join the properties table twice (once for density, once for boiling point) and apply multiple conditions in the WHERE clause. This finds materials that meet both criteria simultaneously.

---

## Query 5: Complex WHERE Clause with Multiple Conditions
**Find materials with complete property data (all 4 main properties present) and valid status**

```sql
SELECT 
    m.id,
    m.name,
    m.chemical_formula,
    m.validation_status,
    COUNT(p.id) as property_count
FROM materials m
LEFT JOIN properties p ON m.id = p.material_id
WHERE m.validation_status = 'valid'
GROUP BY m.id, m.name, m.chemical_formula, m.validation_status
HAVING COUNT(p.id) >= 4
ORDER BY property_count DESC, m.name;
```

**Explanation**: This query uses a LEFT JOIN to count properties per material, filters by validation status, and uses HAVING to ensure materials have at least 4 properties. It demonstrates GROUP BY with HAVING clause for post-aggregation filtering.

---

## Additional Useful Queries

### Find materials missing specific properties
```sql
SELECT 
    m.name,
    m.chemical_formula
FROM materials m
WHERE m.id NOT IN (
    SELECT DISTINCT material_id 
    FROM properties 
    WHERE property_name = 'density'
);
```

### Get property statistics for all numeric properties
```sql
SELECT 
    property_name,
    COUNT(*) as count,
    AVG(property_value) as mean,
    MIN(property_value) as min_value,
    MAX(property_value) as max_value,
    STDDEV(property_value) as stddev
FROM properties
WHERE property_value IS NOT NULL
GROUP BY property_name
ORDER BY property_name;
```

### Find materials collected in the last 30 days
```sql
SELECT 
    name,
    chemical_formula,
    collection_timestamp
FROM materials
WHERE collection_timestamp >= datetime('now', '-30 days')
ORDER BY collection_timestamp DESC;
```

