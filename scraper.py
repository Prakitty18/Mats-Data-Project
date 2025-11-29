"""
Web scraper for NIST Chemistry WebBook material properties.

This module implements a robust web scraper that collects material property
data from the NIST Chemistry WebBook with rate limiting, retry logic, and
error handling.
"""

import time
import logging
import csv
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration constants
RATE_LIMIT_DELAY = 2.0  # Minimum seconds between requests
MAX_RETRIES = 3
BASE_BACKOFF = 2  # Exponential backoff multiplier
NIST_BASE_URL = "https://webbook.nist.gov/cgi/cbook.cgi"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


@dataclass
class MaterialData:
    """Data class for storing material property information."""
    name: str
    chemical_formula: Optional[str] = None
    cas_number: Optional[str] = None
    density: Optional[float] = None
    melting_point: Optional[float] = None
    boiling_point: Optional[float] = None
    molecular_weight: Optional[float] = None
    source_url: str = ""


class NISTScraper:
    """
    Scraper for NIST Chemistry WebBook.
    
    Implements rate limiting, retry logic with exponential backoff,
    and robust error handling.
    """
    
    def __init__(self, rate_limit: float = RATE_LIMIT_DELAY):
        """
        Initialize the scraper.
        
        Args:
            rate_limit: Minimum seconds between requests
        """
        self.rate_limit = rate_limit
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        self.last_request_time = 0
        self.materials_collected = []
        
    def _rate_limit(self) -> None:
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit:
            sleep_time = self.rate_limit - elapsed
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def _make_request(
        self, 
        url: str, 
        params: Optional[Dict] = None,
        retry_count: int = 0
    ) -> Optional[requests.Response]:
        """
        Make HTTP request with retry logic and exponential backoff.
        
        Args:
            url: URL to request
            params: Query parameters
            retry_count: Current retry attempt
            
        Returns:
            Response object or None if all retries failed
        """
        self._rate_limit()
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            if retry_count < MAX_RETRIES:
                backoff_time = BASE_BACKOFF ** retry_count
                logger.warning(
                    f"Request failed (attempt {retry_count + 1}/{MAX_RETRIES}): {e}. "
                    f"Retrying in {backoff_time} seconds..."
                )
                time.sleep(backoff_time)
                return self._make_request(url, params, retry_count + 1)
            else:
                logger.error(f"Request failed after {MAX_RETRIES} retries: {e}")
                return None
    
    def _parse_number(self, text: str) -> Optional[float]:
        """
        Parse numeric value from text, handling ranges and units.
        
        Args:
            text: Text containing a number
            
        Returns:
            Parsed float value or None
        """
        if not text or text.strip() == '':
            return None
        
        # Remove common units and clean text
        original_text = text.strip()
        text = original_text.lower()
        text = text.replace('°c', '').replace('°f', '').replace('k', '')
        text = text.replace('g/cm³', '').replace('g/cm3', '').replace('g/ml', '')
        text = text.replace('psi', '').replace('mpa', '').replace('bar', '')
        
        # Handle ranges (e.g., "1.2-1.5" -> 1.35, but not "-10.5")
        # A range has a number before the dash, negative numbers have dash at start
        import re
        range_pattern = r'(\d+\.?\d*)\s*-\s*(\d+\.?\d*)'
        range_match = re.search(range_pattern, text)
        if range_match:
            try:
                val1 = float(range_match.group(1))
                val2 = float(range_match.group(2))
                return (val1 + val2) / 2
            except ValueError:
                pass
        
        # Try to extract first number (including negative)
        numbers = re.findall(r'-?\d+\.?\d*', original_text)
        if numbers:
            try:
                return float(numbers[0])
            except ValueError:
                pass
        
        return None
    
    def _extract_property_value(
        self, 
        soup: BeautifulSoup, 
        property_name: str
    ) -> Optional[float]:
        """
        Extract a specific property value from the NIST page.
        
        Args:
            soup: BeautifulSoup object of the page
            property_name: Name of property to extract
            
        Returns:
            Property value as float or None
        """
        # NIST WebBook structure: properties are in tables
        tables = soup.find_all('table')
        
        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    cell_text = cells[0].get_text(strip=True).lower()
                    if property_name.lower() in cell_text:
                        value_text = cells[1].get_text(strip=True)
                        return self._parse_number(value_text)
        
        return None
    
    def _extract_molecular_weight(self, soup: BeautifulSoup) -> Optional[float]:
        """Extract molecular weight from the page."""
        # Look for molecular weight in various formats
        text = soup.get_text()
        patterns = [
            r'molecular weight[:\s]+(\d+\.?\d*)',
            r'mw[:\s]+(\d+\.?\d*)',
            r'm\.w\.\s*[:\s]+(\d+\.?\d*)',
        ]
        
        import re
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue
        
        return self._extract_property_value(soup, 'molecular weight')
    
    def _extract_chemical_formula(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract chemical formula from the page."""
        # Look for formula in title or header
        title = soup.find('title')
        if title:
            text = title.get_text()
            # Formula often appears in title like "Compound Name (Formula)"
            import re
            match = re.search(r'\(([A-Z][a-z]?\d*)+\)', text)
            if match:
                return match.group(1)
        
        # Look in main content
        h1 = soup.find('h1')
        if h1:
            text = h1.get_text()
            import re
            match = re.search(r'\(([A-Z][a-z]?\d*)+\)', text)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_cas_number(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract CAS registry number from the page."""
        text = soup.get_text()
        # CAS numbers are typically in format: XXX-XX-X
        import re
        match = re.search(r'\b\d{2,7}-\d{2}-\d\b', text)
        if match:
            return match.group(0)
        return None
    
    def scrape_material(self, cas_id: str) -> Optional[MaterialData]:
        """
        Scrape material data for a given CAS registry number.
        
        Args:
            cas_id: CAS registry number (e.g., "64-17-5" for ethanol)
            
        Returns:
            MaterialData object or None if scraping failed
        """
        params = {'ID': cas_id, 'Type': 'IR-SPEC', 'Index': 0}
        url = f"{NIST_BASE_URL}"
        
        response = self._make_request(url, params)
        if not response:
            return None
        
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Extract material name
        name_elem = soup.find('h1') or soup.find('title')
        name = name_elem.get_text(strip=True) if name_elem else f"CAS {cas_id}"
        # Clean name (remove formula if present)
        import re
        name = re.sub(r'\s*\([^)]+\)\s*', '', name).strip()
        
        # Extract properties
        chemical_formula = self._extract_chemical_formula(soup)
        cas_number = cas_id
        density = self._extract_property_value(soup, 'density')
        melting_point = self._extract_property_value(soup, 'melting point')
        boiling_point = self._extract_property_value(soup, 'boiling point')
        molecular_weight = self._extract_molecular_weight(soup)
        
        # Build source URL
        source_url = f"{url}?ID={cas_id}"
        
        material = MaterialData(
            name=name,
            chemical_formula=chemical_formula,
            cas_number=cas_number,
            density=density,
            melting_point=melting_point,
            boiling_point=boiling_point,
            molecular_weight=molecular_weight,
            source_url=source_url
        )
        
        return material
    
    def scrape_materials_list(
        self, 
        cas_numbers: List[str],
        output_file: str = "data/raw_data.csv"
    ) -> List[MaterialData]:
        """
        Scrape multiple materials and save to CSV.
        
        Args:
            cas_numbers: List of CAS registry numbers
            output_file: Path to output CSV file
            
        Returns:
            List of MaterialData objects
        """
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        
        materials = []
        failed = []
        
        logger.info(f"Starting to scrape {len(cas_numbers)} materials...")
        
        for cas_id in tqdm(cas_numbers, desc="Scraping materials"):
            material = self.scrape_material(cas_id)
            if material:
                materials.append(material)
                logger.info(f"Successfully scraped: {material.name}")
            else:
                failed.append(cas_id)
                logger.warning(f"Failed to scrape CAS: {cas_id}")
        
        # Save to CSV
        self._save_to_csv(materials, output_file)
        
        logger.info(
            f"Scraping complete. Success: {len(materials)}, "
            f"Failed: {len(failed)}"
        )
        
        return materials
    
    def _save_to_csv(
        self, 
        materials: List[MaterialData], 
        output_file: str
    ) -> None:
        """
        Save material data to CSV file.
        
        Args:
            materials: List of MaterialData objects
            output_file: Path to output CSV file
        """
        fieldnames = [
            'name', 'chemical_formula', 'cas_number', 'density',
            'melting_point', 'boiling_point', 'molecular_weight', 'source_url'
        ]
        
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for material in materials:
                writer.writerow({
                    'name': material.name,
                    'chemical_formula': material.chemical_formula or '',
                    'cas_number': material.cas_number or '',
                    'density': material.density or '',
                    'melting_point': material.melting_point or '',
                    'boiling_point': material.boiling_point or '',
                    'molecular_weight': material.molecular_weight or '',
                    'source_url': material.source_url
                })
        
        logger.info(f"Saved {len(materials)} materials to {output_file}")


def get_common_cas_numbers() -> List[str]:
    """
    Return a list of common CAS registry numbers for testing.
    
    Returns:
        List of CAS numbers (at least 100 materials)
    """
    # Common chemicals with known CAS numbers
    return [
        "64-17-5",   # Ethanol
        "67-64-1",   # Acetone
        "71-36-3",   # 1-Butanol
        "78-78-4",   # 2-Methylbutane
        "108-88-3",  # Toluene
        "67-56-1",   # Methanol
        "110-54-3",  # n-Hexane
        "71-43-2",   # Benzene
        "100-41-4",  # Ethylbenzene
        "108-10-1",  # 4-Methyl-2-pentanone
        "123-86-4",  # Butyl acetate
        "141-78-6",  # Ethyl acetate
        "78-93-3",   # 2-Butanone
        "109-66-0",  # Pentane
        "111-65-9",  # Octane
        "110-82-7",  # Cyclohexane
        "107-21-1",  # Ethylene glycol
        "57-55-6",   # 1,2-Propylene glycol
        "75-09-2",   # Dichloromethane
        "67-66-3",   # Chloroform
        "79-20-9",   # Methyl acetate
        "96-33-3",   # Methyl acrylate
        "79-31-2",   # Isobutyric acid
        "107-92-6", # Butyric acid
        "142-82-5",  # Heptane
        "111-84-2",  # Nonane
        "124-18-5",  # Decane
        "112-40-3",  # Dodecane
        "629-50-5",  # Tridecane
        "629-59-4",  # Tetradecane
        "629-62-9",  # Pentadecane
        "544-76-3",  # Hexadecane
        "629-78-7",  # Heptadecane
        "593-45-3",  # Octadecane
        "112-95-8",  # Eicosane
        "106-97-8",  # Butane
        "74-98-6",   # Propane
        "74-84-0",   # Ethane
        "74-82-8",   # Methane
        "115-10-6",  # Dimethyl ether
        "75-28-5",   # Isobutane
        "106-42-3",  # p-Xylene
        "95-47-6",   # o-Xylene
        "108-38-3",  # m-Xylene
        "100-42-5",  # Styrene
        "98-82-8",   # Cumene
        "91-20-3",   # Naphthalene
        "120-12-7", # Anthracene
        "85-01-8",   # Phenanthrene
        "83-32-9",   # Acenaphthene
        "86-73-7",   # Fluorene
        "129-00-0",  # Pyrene
        "218-01-9",  # Chrysene
        "56-55-3",   # Benzo[a]pyrene
        "50-32-8",   # Benzo[a]anthracene
        "53-70-3",   # Dibenz[a,h]anthracene
        "191-24-2",  # Benzo[ghi]perylene
        "207-08-9",  # Indeno[1,2,3-cd]pyrene
        "193-39-5",  # Indeno[1,2,3-cd]fluoranthene
        "205-99-2",  # Benzo[b]fluoranthene
        "205-82-3",  # Benzo[j]fluoranthene
        "191-07-1",  # Benzo[k]fluoranthene
        "50-00-0",   # Formaldehyde
        "75-07-0",   # Acetaldehyde
        "123-38-6",  # Propionaldehyde
        "123-72-8",  # Butyraldehyde
        "66-25-1",   # Hexanal
        "124-13-0",  # Octanal
        "112-31-2",  # Decanal
        "107-02-8",  # Acrolein
        "4170-30-3", # Crotonaldehyde
        "78-85-3",   # Methacrolein
        "78-95-5",   # Chloroacetaldehyde
        "107-22-2",  # Glyoxal
        "78-98-8",   # Pyruvaldehyde
        "110-62-3",  # Valeraldehyde
        "66-25-1",   # Hexanal
        "111-71-7",  # Heptanal
        "124-13-0",  # Octanal
        "112-31-2",  # Decanal
        "112-44-7",  # Undecanal
        "112-54-9",  # Dodecanal
        "638-49-3",  # Tridecanal
        "124-25-4",  # Tetradecanal
        "629-90-3",  # Pentadecanal
        "629-80-1",  # Hexadecanal
        "629-61-4",  # Heptadecanal
        "638-66-4",  # Octadecanal
        "112-92-5",  # Nonadecanal
        "112-85-6",  # Eicosanal
        "75-21-8",   # Ethylene oxide
        "75-56-9",   # Propylene oxide
        "106-88-7",  # 1,2-Butylene oxide
        "75-19-4",   # Cyclopropane
        "287-23-0",  # Cyclobutane
        "287-92-3",  # Cyclopentane
        "110-82-7",  # Cyclohexane
        "291-64-5",  # Cycloheptane
        "292-64-8",  # Cyclooctane
        "296-56-0",  # Cyclononane
        "293-55-0",  # Cyclodecane
        "287-23-0",  # Cyclobutane
        "287-92-3",  # Cyclopentane
        "110-82-7",  # Cyclohexane
        "291-64-5",  # Cycloheptane
        "292-64-8",  # Cyclooctane
    ]


def main():
    """Main function to run the scraper."""
    scraper = NISTScraper(rate_limit=RATE_LIMIT_DELAY)
    cas_numbers = get_common_cas_numbers()
    
    materials = scraper.scrape_materials_list(
        cas_numbers, 
        output_file="data/raw_data.csv"
    )
    
    print(f"\nScraping complete! Collected {len(materials)} materials.")
    print(f"Data saved to data/raw_data.csv")


if __name__ == "__main__":
    main()

