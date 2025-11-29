"""
Unit tests for validator module.

Tests validation rules, data cleaning, and edge cases.
"""

import unittest
import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from validator import (
    DataValidator,
    ValidationResult,
    DENSITY_MIN,
    DENSITY_MAX,
    MELTING_POINT_MIN,
    MELTING_POINT_MAX
)


class TestDataValidator(unittest.TestCase):
    """Test cases for DataValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = DataValidator()
    
    def test_validate_chemical_formula_valid(self):
        """Test validation of valid chemical formulas."""
        valid_formulas = ["H2O", "CO2", "C6H12O6", "NaCl", "CaCO3"]
        
        for formula in valid_formulas:
            result = self.validator.validate_chemical_formula(formula)
            self.assertTrue(result.is_valid, f"Formula {formula} should be valid")
            self.assertEqual(result.cleaned_value, formula)
    
    def test_validate_chemical_formula_invalid(self):
        """Test validation of invalid chemical formulas."""
        invalid_formulas = ["", None, "h2o", "123", "abc", "H2O-"]
        
        for formula in invalid_formulas:
            result = self.validator.validate_chemical_formula(formula)
            if formula is None or formula == "":
                self.assertFalse(result.is_valid)
                self.assertEqual(result.error_type, 'missing_data')
            else:
                self.assertFalse(result.is_valid)
    
    def test_validate_density_valid(self):
        """Test validation of valid density values."""
        valid_densities = [0.5, 1.0, 5.0, 10.0, 19.5]
        
        for density in valid_densities:
            result = self.validator.validate_density(density)
            self.assertTrue(result.is_valid, f"Density {density} should be valid")
            self.assertEqual(result.cleaned_value, density)
    
    def test_validate_density_invalid_range(self):
        """Test validation of density values outside valid range."""
        invalid_densities = [-1.0, 0.05, 25.0, 100.0]
        
        for density in invalid_densities:
            result = self.validator.validate_density(density)
            self.assertFalse(result.is_valid)
            self.assertEqual(result.error_type, 'range_error')
    
    def test_validate_density_invalid_type(self):
        """Test validation of non-numeric density values."""
        invalid_values = ["not a number", "abc", None, ""]
        
        for value in invalid_values:
            result = self.validator.validate_density(value)
            self.assertFalse(result.is_valid)
            if value is None or value == "":
                self.assertEqual(result.error_type, 'missing_data')
            else:
                self.assertEqual(result.error_type, 'type_error')
    
    def test_validate_melting_point_valid(self):
        """Test validation of valid melting point values."""
        valid_points = [-200.0, 0.0, 100.0, 1000.0, 3000.0]
        
        for point in valid_points:
            result = self.validator.validate_melting_point(point)
            self.assertTrue(result.is_valid, f"Melting point {point} should be valid")
    
    def test_validate_melting_point_invalid(self):
        """Test validation of invalid melting point values."""
        invalid_points = [-300.0, 5000.0, "invalid"]
        
        for point in invalid_points:
            result = self.validator.validate_melting_point(point)
            self.assertFalse(result.is_valid)
    
    def test_handle_range(self):
        """Test handling of property ranges."""
        self.assertEqual(self.validator.handle_range("1.2-1.5"), 1.35)
        self.assertEqual(self.validator.handle_range("10 to 20"), 15.0)
        self.assertIsNone(self.validator.handle_range(""))
        self.assertIsNone(self.validator.handle_range(None))
    
    def test_clean_units_temperature(self):
        """Test unit conversion for temperature."""
        # Fahrenheit to Celsius
        result = self.validator.clean_units("32°F")
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result, 0.0, places=1)
        
        # Kelvin to Celsius
        result = self.validator.clean_units("273.15 K")
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result, 0.0, places=1)
    
    def test_standardize_property_name(self):
        """Test property name standardization."""
        self.assertEqual(
            self.validator.standardize_property_name("mol_weight"),
            "molecular_weight"
        )
        self.assertEqual(
            self.validator.standardize_property_name("mp"),
            "melting_point"
        )
        self.assertEqual(
            self.validator.standardize_property_name("bp"),
            "boiling_point"
        )
    
    def test_validate_and_clean_dataframe(self):
        """Test validation and cleaning of entire DataFrame."""
        df = pd.DataFrame({
            'name': ['Water', 'Invalid'],
            'chemical_formula': ['H2O', 'invalid'],
            'density': [1.0, 25.0],  # Second value out of range
            'melting_point': [0.0, None],
            'boiling_point': [100.0, 200.0],
            'molecular_weight': [18.0, 'not a number']
        })
        
        cleaned_df = self.validator.validate_and_clean_dataframe(df)
        
        # Should have validation_status column
        self.assertIn('validation_status', cleaned_df.columns)
        
        # First row should be valid or incomplete
        self.assertIn(cleaned_df.iloc[0]['validation_status'], ['valid', 'incomplete'])
    
    def test_remove_outliers_iqr(self):
        """Test outlier removal using IQR method."""
        df = pd.DataFrame({
            'value': [1, 2, 3, 4, 5, 100]  # 100 is an outlier
        })
        
        result_df = self.validator.remove_outliers(df, 'value', method='iqr')
        
        self.assertIn('value_is_outlier', result_df.columns)
        self.assertTrue(result_df.iloc[5]['value_is_outlier'])  # Last value is outlier
    
    def test_calculate_quality_metrics(self):
        """Test quality metrics calculation."""
        df = pd.DataFrame({
            'name': ['A', 'B', 'C'],
            'chemical_formula': ['H2O', 'CO2', None],
            'density': [1.0, 2.0, None],
            'melting_point': [0.0, None, 100.0],
            'boiling_point': [100.0, 200.0, None],
            'molecular_weight': [18.0, 44.0, 50.0]
        })
        
        metrics = self.validator.calculate_quality_metrics(df)
        
        self.assertEqual(metrics.total_records, 3)
        self.assertIn('completeness', metrics.__dict__)
        self.assertIn('quality_scores', metrics.__dict__)
        self.assertEqual(len(metrics.quality_scores), 3)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and extreme values."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = DataValidator()
    
    def test_extreme_values(self):
        """Test validation with extreme but valid values."""
        # Minimum valid values
        result = self.validator.validate_density(DENSITY_MIN)
        self.assertTrue(result.is_valid)
        
        result = self.validator.validate_melting_point(MELTING_POINT_MIN)
        self.assertTrue(result.is_valid)
        
        # Maximum valid values
        result = self.validator.validate_density(DENSITY_MAX)
        self.assertTrue(result.is_valid)
        
        result = self.validator.validate_melting_point(MELTING_POINT_MAX)
        self.assertTrue(result.is_valid)
    
    def test_empty_dataframe(self):
        """Test handling of empty DataFrame."""
        df = pd.DataFrame()
        cleaned_df = self.validator.validate_and_clean_dataframe(df)
        self.assertEqual(len(cleaned_df), 0)
    
    def test_all_missing_data(self):
        """Test handling of DataFrame with all missing data."""
        df = pd.DataFrame({
            'name': ['A', 'B'],
            'chemical_formula': [None, None],
            'density': [None, None],
            'melting_point': [None, None]
        })
        
        cleaned_df = self.validator.validate_and_clean_dataframe(df)
        metrics = self.validator.calculate_quality_metrics(cleaned_df)
        
        self.assertEqual(metrics.total_records, 2)
        # Quality scores should be low
        self.assertTrue(all(score < 50 for score in metrics.quality_scores))


if __name__ == '__main__':
    unittest.main()

