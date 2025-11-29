"""
Unit tests for scraper module.

Tests edge cases, error handling, and core scraping functionality.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scraper import NISTScraper, MaterialData


class TestNISTScraper(unittest.TestCase):
    """Test cases for NISTScraper class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.scraper = NISTScraper(rate_limit=0.1)  # Fast rate limit for testing
    
    def test_rate_limiting(self):
        """Test that rate limiting is enforced."""
        import time
        
        start_time = time.time()
        self.scraper._rate_limit()
        self.scraper._rate_limit()
        elapsed = time.time() - start_time
        
        # Should have waited at least rate_limit seconds
        self.assertGreaterEqual(elapsed, 0.1)
    
    def test_parse_number_simple(self):
        """Test parsing simple numeric values."""
        self.assertEqual(self.scraper._parse_number("123.45"), 123.45)
        self.assertEqual(self.scraper._parse_number("42"), 42.0)
        self.assertEqual(self.scraper._parse_number("-10.5"), -10.5)
    
    def test_parse_number_with_units(self):
        """Test parsing numbers with units."""
        self.assertIsNotNone(self.scraper._parse_number("100°C"))
        self.assertIsNotNone(self.scraper._parse_number("1.5 g/cm³"))
        self.assertIsNotNone(self.scraper._parse_number("25.0 K"))
    
    def test_parse_number_range(self):
        """Test parsing number ranges."""
        result = self.scraper._parse_number("1.2-1.5")
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result, 1.35, places=2)
    
    def test_parse_number_empty(self):
        """Test parsing empty or None values."""
        self.assertIsNone(self.scraper._parse_number(""))
        self.assertIsNone(self.scraper._parse_number(None))
        self.assertIsNone(self.scraper._parse_number("   "))
    
    def test_parse_number_invalid(self):
        """Test parsing invalid text."""
        self.assertIsNone(self.scraper._parse_number("not a number"))
        # "abc123def" contains a number, so it's reasonable to extract it
        self.assertIsNotNone(self.scraper._parse_number("abc123def"))
        self.assertEqual(self.scraper._parse_number("abc123def"), 123.0)
    
    @patch('scraper.requests.Session.get')
    def test_make_request_success(self, mock_get):
        """Test successful HTTP request."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        response = self.scraper._make_request("http://example.com")
        
        self.assertIsNotNone(response)
        mock_get.assert_called_once()
    
    @patch('scraper.requests.Session.get')
    def test_make_request_retry(self, mock_get):
        """Test retry logic on failed requests."""
        import requests
        mock_get.side_effect = [
            requests.exceptions.RequestException("Connection error"),
            requests.exceptions.RequestException("Connection error"),
            Mock(status_code=200, raise_for_status=Mock())
        ]
        
        response = self.scraper._make_request("http://example.com", retry_count=0)
        
        # Should have retried
        self.assertEqual(mock_get.call_count, 3)
        self.assertIsNotNone(response)
    
    def test_material_data_creation(self):
        """Test MaterialData dataclass creation."""
        material = MaterialData(
            name="Test Material",
            chemical_formula="H2O",
            density=1.0,
            source_url="http://example.com"
        )
        
        self.assertEqual(material.name, "Test Material")
        self.assertEqual(material.chemical_formula, "H2O")
        self.assertEqual(material.density, 1.0)
        self.assertIsNone(material.melting_point)


class TestDataParsing(unittest.TestCase):
    """Test cases for data parsing functions."""
    
    def test_parse_number_edge_cases(self):
        """Test edge cases in number parsing."""
        scraper = NISTScraper()
        # Very large numbers
        self.assertIsNotNone(scraper._parse_number("1000000"))
        
        # Very small numbers
        self.assertIsNotNone(scraper._parse_number("0.0001"))
        
        # Negative numbers
        self.assertEqual(scraper._parse_number("-273.15"), -273.15)
        
        # Scientific notation (basic support)
        result = scraper._parse_number("1.5e3")
        self.assertIsNotNone(result)


if __name__ == '__main__':
    unittest.main()

