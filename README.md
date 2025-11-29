# Scientific Database Integration System

A complete data collection system that scrapes scientific material property data from the NIST Chemistry WebBook, validates it, stores it in a SQLite database, and demonstrates best practices in code quality.
  
## Project Overview

This project implements a four-part system:

1. **Web Scraping & Data Extraction**: Scrapes material property data from NIST Chemistry WebBook
2. **Data Validation & Processing**: Validates and cleans scraped data
3. **Database Design & Performance**: Stores data in a normalized SQLite database with efficient batch operations
4. **Code Quality & Documentation**: Well-documented, tested code following PEP 8 standards

## Features

- **Robust Web Scraping**: 
  - Rate limiting (2 seconds between requests)
  - Retry logic with exponential backoff
  - Cookie-based session management
  - Handles missing data gracefully

- **Comprehensive Data Validation**:
  - Type checking for all fields
  - Range validation for numeric properties
  - Chemical formula format validation
  - Unit conversion and standardization

- **Efficient Database Operations**:
  - Normalized schema design
  - Batch insert operations
  - Transaction management
  - Indexed queries for performance

- **Quality Assurance**:
  - Unit tests for all modules
  - Data quality reports
  - Comprehensive logging

## Project Structure

```
project/
├── README.md
├── requirements.txt
├── schema.sql
├── scraper.py
├── validator.py
├── database_operations.py
├── data/
│   ├── raw_data.csv
│   └── cleaned_data.csv
├── reports/
│   ├── scraping_report.md
│   └── data_quality_report.md
├── tests/
│   ├── test_scraper.py
│   ├── test_validator.py
│   └── test_database.py
└── materials.db
```

## Installation

1. **Clone or download the project**

2. **Create a virtual environment** (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Step 1: Scrape Data

Run the scraper to collect material property data:

```bash
python scraper.py
```

This will:
- Scrape material data from NIST Chemistry WebBook
- Collect at least 100 materials with 5+ properties each
- Save raw data to `data/raw_data.csv`
- Generate logs in `scraper.log`

**Note**: The scraper includes rate limiting (2 seconds between requests) to respect the website's terms of service. Scraping 100+ materials may take several minutes.

### Step 2: Validate and Clean Data

Run the validator to clean and validate the scraped data:

```bash
python validator.py
```

This will:
- Validate all data fields
- Clean and standardize property values
- Convert units to consistent format
- Generate quality metrics
- Save cleaned data to `data/cleaned_data.csv`
- Generate quality report in `reports/data_quality_report.md`

### Step 3: Load Data into Database

Load the cleaned data into the SQLite database:

```bash
python database_operations.py
```

This will:
- Create database schema (if not exists)
- Load materials and properties from CSV
- Perform batch inserts for efficiency
- Display loading statistics

### Step 4: Run Example Queries

Query the database using SQLite:

```bash
sqlite3 materials.db
```

Then run queries from `example_queries.md`:

```sql
-- Example: Find materials with density > 5 g/cm³
SELECT m.name, p.property_value as density
FROM materials m
JOIN properties p ON m.id = p.material_id
WHERE p.property_name = 'density' AND p.property_value > 5.0;
```

### Step 5: Run Tests

Execute unit tests:

```bash
pytest tests/
```

Or using unittest:

```bash
python -m pytest tests/
```

## Configuration

### Rate Limiting

Adjust the rate limit in `scraper.py`:

```python
RATE_LIMIT_DELAY = 2.0  # Seconds between requests
```

### Validation Ranges

Modify validation ranges in `validator.py`:

```python
DENSITY_MIN = 0.1  # g/cm³
DENSITY_MAX = 20.0  # g/cm³
MELTING_POINT_MIN = -273.0  # °C
MELTING_POINT_MAX = 4000.0  # °C
```

### Batch Size

Adjust batch insert size in `database_operations.py`:

```python
BATCH_SIZE = 100  # Records per batch
```

## Database Schema

### Materials Table
- `id`: Primary key
- `name`: Material name
- `chemical_formula`: Chemical formula
- `cas_number`: CAS registry number
- `source_url`: Source URL
- `collection_timestamp`: When data was collected
- `validation_status`: Validation status (valid/invalid/incomplete)

### Properties Table
- `id`: Primary key
- `material_id`: Foreign key to materials
- `property_name`: Name of property (density, melting_point, etc.)
- `property_value`: Numeric property value
- `property_unit`: Unit of measurement
- `property_value_text`: Text representation

## Example Queries

See `example_queries.md` for 5 comprehensive example queries including:
- Property-based filtering
- Statistical aggregations
- Sorting and limiting
- Multi-table joins
- Complex WHERE clauses

## Testing

The project includes unit tests for:

- **Scraper**: Rate limiting, retry logic, data parsing
- **Validator**: Validation rules, data cleaning, edge cases
- **Database**: Schema creation, batch operations, queries

Run all tests:
```bash
pytest tests/ -v
```

Run specific test file:
```bash
pytest tests/test_scraper.py -v
```

## Logging

All modules generate log files:
- `scraper.log`: Scraping operations and errors
- `validator.log`: Validation and cleaning operations
- `database.log`: Database operations

Logs are also printed to console with INFO level by default.

## Known Limitations

1. **Scraping Speed**: Rate limiting (2 seconds between requests) means scraping 100+ materials takes time. This is intentional to respect website terms of service.

2. **Data Availability**: Not all materials in NIST WebBook have complete property data. Some properties may be missing.

3. **Chemical Formula Validation**: The regex pattern for chemical formulas is basic and may not catch all edge cases.

4. **Unit Conversion**: Unit conversion handles common cases but may not cover all possible unit formats.

## Potential Improvements

1. **Parallel Scraping**: Implement multi-threaded scraping with proper rate limiting
2. **Caching**: Cache scraped pages to avoid re-scraping
3. **API Integration**: Use NIST API if available instead of web scraping
4. **Advanced Validation**: Implement more sophisticated chemical formula validation
5. **Progress Tracking**: Add progress bars for long-running operations
6. **Configuration File**: Use YAML/JSON config file for all parameters
7. **Data Export**: Add support for exporting to other formats (JSON, Excel)

## Dependencies

- `requests>=2.31.0`: HTTP requests
- `beautifulsoup4>=4.12.0`: HTML parsing
- `lxml>=4.9.0`: XML/HTML parser
- `pandas>=2.0.0`: Data manipulation
- `pytest>=7.4.0`: Testing framework
- `python-dotenv>=1.0.0`: Environment variables
- `tqdm>=4.66.0`: Progress bars

## License

This project is for educational purposes. Please respect the terms of service of the NIST Chemistry WebBook when using this scraper.

## Contact

For questions or issues, please refer to the project documentation or create an issue in the repository.

