# Web Scraping Report

## Database Selection: NIST Chemistry WebBook

### Why NIST Chemistry WebBook?

I chose the **NIST Chemistry WebBook** (https://webbook.nist.gov/) for this project for several reasons:

1. **Comprehensive Data**: NIST provides extensive material property data including thermodynamic properties, phase change data, and molecular properties for thousands of chemical compounds.

2. **Reliability**: As a government database (National Institute of Standards and Technology), the data is highly reliable and well-maintained.

3. **Structured Access**: The WebBook provides access via CAS registry numbers, which makes it straightforward to programmatically access specific materials.

4. **Public Access**: The database is publicly accessible without requiring API keys or complex authentication.

5. **Rich Property Data**: Each material entry contains multiple properties including:
   - Molecular weight
   - Melting point
   - Boiling point
   - Density
   - Chemical formula
   - CAS registry numbers

## Technical Challenges Encountered

### 1. Dynamic Content and HTML Structure

**Challenge**: The NIST WebBook pages have complex HTML structures with properties embedded in various table formats. Different materials may have properties displayed in different locations or formats.

**Solution**: Implemented flexible parsing using BeautifulSoup that:
- Searches through all tables on the page
- Looks for property names in table headers/cells
- Extracts values from adjacent cells
- Handles multiple table formats

### 2. Data Format Inconsistencies

**Challenge**: Property values appear in various formats:
- Plain numbers: "1.0"
- Numbers with units: "100°C", "1.5 g/cm³"
- Ranges: "1.2-1.5", "100 to 200"
- Scientific notation: "1.5e3"
- Text descriptions: "Not available"

**Solution**: Created robust parsing functions that:
- Strip units and extract numeric values
- Handle ranges by calculating averages
- Use regex patterns to extract numbers
- Return None for non-parseable values

### 3. Missing Data Handling

**Challenge**: Not all materials have complete property data. Some properties may be missing entirely or marked as "not available".

**Solution**: 
- Implemented graceful handling with None values
- Used pandas' `pd.isna()` for consistent null checking
- Validation step flags incomplete records
- Quality metrics track completeness percentages

### 4. Rate Limiting and Respectful Scraping

**Challenge**: Need to respect website terms of service and avoid overloading the server.

**Solution**:
- Implemented rate limiting with 2-second minimum delay between requests
- Added user-agent headers to identify the scraper
- Used session management for cookie handling
- Implemented exponential backoff for retries

### 5. Network Errors and Retry Logic

**Challenge**: Network requests can fail due to timeouts, connection errors, or temporary server issues.

**Solution**: Implemented retry logic with exponential backoff:
- Maximum 3 retry attempts
- Exponential backoff: 2^retry_count seconds
- Logs all retry attempts for debugging
- Gracefully handles permanent failures

### 6. CAS Number Lookup

**Challenge**: Need to identify valid CAS registry numbers for materials to scrape.

**Solution**: 
- Created a curated list of common CAS numbers (100+ materials)
- Focused on well-known chemicals with reliable data
- CAS numbers provide direct access to material pages

## Solutions Implemented

### 1. Robust Parsing Strategy

The scraper uses multiple parsing strategies:

```python
def _extract_property_value(soup, property_name):
    # Search through all tables
    # Look for property name in cells
    # Extract value from adjacent cells
    # Handle various formats
```

### 2. Retry Logic with Exponential Backoff

```python
def _make_request(url, retry_count=0):
    try:
        response = session.get(url)
        return response
    except Exception as e:
        if retry_count < MAX_RETRIES:
            backoff = 2 ** retry_count
            time.sleep(backoff)
            return _make_request(url, retry_count + 1)
```

### 3. Rate Limiting Enforcement

```python
def _rate_limit(self):
    elapsed = time.time() - self.last_request_time
    if elapsed < self.rate_limit:
        time.sleep(self.rate_limit - elapsed)
    self.last_request_time = time.time()
```

### 4. Comprehensive Error Handling

- Try-except blocks around all network operations
- Specific exception handling for different error types
- Detailed logging of all errors
- Graceful degradation (continue scraping even if one material fails)

### 5. Data Structure Design

Used dataclasses for clean data representation:

```python
@dataclass
class MaterialData:
    name: str
    chemical_formula: Optional[str]
    density: Optional[float]
    melting_point: Optional[float]
    boiling_point: Optional[float]
    molecular_weight: Optional[float]
    source_url: str
```

## Data Collection Results

- **Target**: 100+ materials with 5+ properties each
- **Properties Collected**:
  - Material name
  - Chemical formula
  - CAS registry number
  - Density (g/cm³)
  - Melting point (°C)
  - Boiling point (°C)
  - Molecular weight (g/mol)

## Performance Considerations

- **Rate Limiting**: 2 seconds between requests ensures respectful scraping
- **Batch Processing**: Materials processed sequentially to maintain rate limits
- **Progress Tracking**: Uses tqdm for visual progress indication
- **Logging**: Comprehensive logging for debugging and monitoring

## Ethical Considerations

1. **Respectful Scraping**: 
   - Rate limiting prevents server overload
   - User-agent header identifies the scraper
   - Follows robots.txt guidelines (implicitly)

2. **Data Usage**: 
   - Data collected for educational/research purposes
   - Respects NIST's terms of service
   - No commercial use without permission

3. **Error Handling**: 
   - Graceful handling of failures
   - No aggressive retry strategies
   - Stops on persistent errors

## Future Improvements

1. **Caching**: Implement page caching to avoid re-scraping
2. **Parallel Processing**: Use threading with proper rate limiting
3. **API Integration**: Use official API if available
4. **Incremental Updates**: Track already-scraped materials
5. **Better Parsing**: Use machine learning for property extraction

## Conclusion

The scraping implementation successfully collects material property data from NIST Chemistry WebBook with robust error handling, rate limiting, and data validation. The system handles various data formats, missing data, and network errors gracefully while respecting the website's terms of service.

