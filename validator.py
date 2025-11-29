"""
Data validation and cleaning module for material property data.

This module implements validation rules, data cleaning functions, and
quality assessment for scientific material property data.
"""

import re
import logging
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
from dataclasses import dataclass

import pandas as pd

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('validator.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Validation constants
DENSITY_MIN = 0.1  # g/cm³
DENSITY_MAX = 20.0  # g/cm³
MELTING_POINT_MIN = -273.0  # °C (absolute zero)
MELTING_POINT_MAX = 4000.0  # °C
BOILING_POINT_MIN = -273.0  # °C
BOILING_POINT_MAX = 6000.0  # °C
MOLECULAR_WEIGHT_MIN = 1.0  # g/mol
MOLECULAR_WEIGHT_MAX = 10000.0  # g/mol

# Chemical formula regex pattern
CHEMICAL_FORMULA_PATTERN = re.compile(
    r'^[A-Z][a-z]?\d*([A-Z][a-z]?\d*)*$|^[A-Z][a-z]?\d*([A-Z][a-z]?\d*)*·\d*H₂O$'
)


@dataclass
class ValidationResult:
    """Result of validation for a single field."""
    is_valid: bool
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    cleaned_value: Any = None


@dataclass
class QualityMetrics:
    """Data quality metrics for a dataset."""
    total_records: int
    completeness: Dict[str, float]
    validation_errors: Dict[str, int]
    quality_scores: List[float]
    summary_stats: Dict[str, Dict[str, float]]


class DataValidator:
    """
    Validator for material property data.
    
    Implements validation rules, data cleaning, and quality assessment.
    """
    
    def __init__(self):
        """Initialize the validator."""
        self.validation_errors = {
            'type_error': 0,
            'range_error': 0,
            'format_error': 0,
            'missing_data': 0
        }
    
    def validate_chemical_formula(self, formula: Optional[str]) -> ValidationResult:
        """
        Validate chemical formula format.
        
        Args:
            formula: Chemical formula string
            
        Returns:
            ValidationResult object
        """
        if pd.isna(formula) or formula == '' or formula is None:
            return ValidationResult(
                is_valid=False,
                error_type='missing_data',
                error_message='Chemical formula is missing',
                cleaned_value=None
            )
        
        formula = str(formula).strip()
        
        # Basic validation: should start with capital letter
        if not formula[0].isupper():
            return ValidationResult(
                is_valid=False,
                error_type='format_error',
                error_message=f'Invalid formula format: {formula}',
                cleaned_value=formula
            )
        
        # Check against regex pattern
        if not CHEMICAL_FORMULA_PATTERN.match(formula):
            return ValidationResult(
                is_valid=False,
                error_type='format_error',
                error_message=f'Invalid formula format: {formula}',
                cleaned_value=formula
            )
        
        return ValidationResult(
            is_valid=True,
            cleaned_value=formula
        )
    
    def validate_numeric_range(
        self,
        value: Any,
        field_name: str,
        min_val: float,
        max_val: float
    ) -> ValidationResult:
        """
        Validate numeric value is within specified range.
        
        Args:
            value: Value to validate
            field_name: Name of the field
            min_val: Minimum allowed value
            max_val: Maximum allowed value
            
        Returns:
            ValidationResult object
        """
        if pd.isna(value) or value == '' or value is None:
            return ValidationResult(
                is_valid=False,
                error_type='missing_data',
                error_message=f'{field_name} is missing',
                cleaned_value=None
            )
        
        try:
            num_value = float(value)
        except (ValueError, TypeError):
            return ValidationResult(
                is_valid=False,
                error_type='type_error',
                error_message=f'{field_name} is not numeric: {value}',
                cleaned_value=None
            )
        
        if num_value < min_val or num_value > max_val:
            return ValidationResult(
                is_valid=False,
                error_type='range_error',
                error_message=(
                    f'{field_name} {num_value} is outside valid range '
                    f'[{min_val}, {max_val}]'
                ),
                cleaned_value=num_value
            )
        
        return ValidationResult(
            is_valid=True,
            cleaned_value=num_value
        )
    
    def validate_density(self, value: Any) -> ValidationResult:
        """Validate density value."""
        return self.validate_numeric_range(
            value, 'Density', DENSITY_MIN, DENSITY_MAX
        )
    
    def validate_melting_point(self, value: Any) -> ValidationResult:
        """Validate melting point value."""
        return self.validate_numeric_range(
            value, 'Melting point', MELTING_POINT_MIN, MELTING_POINT_MAX
        )
    
    def validate_boiling_point(self, value: Any) -> ValidationResult:
        """Validate boiling point value."""
        return self.validate_numeric_range(
            value, 'Boiling point', BOILING_POINT_MIN, BOILING_POINT_MAX
        )
    
    def validate_molecular_weight(self, value: Any) -> ValidationResult:
        """Validate molecular weight value."""
        return self.validate_numeric_range(
            value, 'Molecular weight', 
            MOLECULAR_WEIGHT_MIN, MOLECULAR_WEIGHT_MAX
        )
    
    def clean_units(self, text: str, target_unit: str = 'metric') -> Optional[float]:
        """
        Convert units to consistent metric system.
        
        Args:
            text: Text containing value and unit
            target_unit: Target unit system ('metric' or 'si')
            
        Returns:
            Converted numeric value or None
        """
        if pd.isna(text) or text == '':
            return None
        
        text = str(text).strip().lower()
        
        # Temperature conversions (°F to °C, K to °C)
        if '°f' in text or 'fahrenheit' in text:
            match = re.search(r'-?\d+\.?\d*', text)
            if match:
                fahrenheit = float(match.group(0))
                return (fahrenheit - 32) * 5 / 9
        
        if 'k' in text and ('kelvin' in text or re.search(r'\d+\s*k\b', text)):
            match = re.search(r'-?\d+\.?\d*', text)
            if match:
                kelvin = float(match.group(0))
                return kelvin - 273.15
        
        # Pressure conversions (psi to MPa, bar to MPa)
        if 'psi' in text:
            match = re.search(r'-?\d+\.?\d*', text)
            if match:
                psi = float(match.group(0))
                return psi * 0.00689476  # Convert to MPa
        
        if 'bar' in text:
            match = re.search(r'-?\d+\.?\d*', text)
            if match:
                bar = float(match.group(0))
                return bar * 0.1  # Convert to MPa
        
        # Extract numeric value
        match = re.search(r'-?\d+\.?\d*', text)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                pass
        
        return None
    
    def handle_range(self, text: str) -> Optional[float]:
        """
        Handle property ranges by calculating average.
        
        Args:
            text: Text containing range (e.g., "1.2-1.5")
            
        Returns:
            Average value or None
        """
        if pd.isna(text) or text == '':
            return None
        
        text = str(text).strip()
        
        # Look for range pattern (e.g., "1.2-1.5", "1.2 to 1.5")
        range_patterns = [
            r'(-?\d+\.?\d*)\s*-\s*(-?\d+\.?\d*)',
            r'(-?\d+\.?\d*)\s+to\s+(-?\d+\.?\d*)',
            r'(-?\d+\.?\d*)\s*–\s*(-?\d+\.?\d*)',  # en dash
            r'(-?\d+\.?\d*)\s*—\s*(-?\d+\.?\d*)',  # em dash
        ]
        
        for pattern in range_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    val1 = float(match.group(1))
                    val2 = float(match.group(2))
                    return (val1 + val2) / 2
                except ValueError:
                    continue
        
        # If no range found, try to extract single value
        match = re.search(r'-?\d+\.?\d*', text)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                pass
        
        return None
    
    def standardize_property_name(self, name: str) -> str:
        """
        Standardize property names to consistent format.
        
        Args:
            name: Property name to standardize
            
        Returns:
            Standardized property name
        """
        name = str(name).strip().lower()
        
        # Mapping of variations to standard names
        mappings = {
            'mol_weight': 'molecular_weight',
            'mol wt': 'molecular_weight',
            'molecular wt': 'molecular_weight',
            'mw': 'molecular_weight',
            'm.w.': 'molecular_weight',
            'mp': 'melting_point',
            'm.p.': 'melting_point',
            'melting pt': 'melting_point',
            'bp': 'boiling_point',
            'b.p.': 'boiling_point',
            'boiling pt': 'boiling_point',
        }
        
        return mappings.get(name, name)
    
    def remove_outliers(
        self,
        df: pd.DataFrame,
        column: str,
        method: str = 'iqr'
    ) -> pd.DataFrame:
        """
        Remove outliers from a numeric column.
        
        Args:
            df: DataFrame to process
            column: Column name
            method: Method to use ('iqr' or 'zscore')
            
        Returns:
            DataFrame with outliers flagged
        """
        df = df.copy()
        
        if column not in df.columns:
            return df
        
        numeric_col = pd.to_numeric(df[column], errors='coerce')
        
        if method == 'iqr':
            Q1 = numeric_col.quantile(0.25)
            Q3 = numeric_col.quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outlier_mask = (numeric_col < lower_bound) | (numeric_col > upper_bound)
        elif method == 'zscore':
            mean = numeric_col.mean()
            std = numeric_col.std()
            if std > 0:
                z_scores = (numeric_col - mean) / std
                outlier_mask = (z_scores < -3) | (z_scores > 3)
            else:
                outlier_mask = pd.Series([False] * len(df))
        else:
            return df
        
        df[f'{column}_is_outlier'] = outlier_mask
        
        return df
    
    def validate_and_clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Validate and clean entire DataFrame.
        
        Args:
            df: Input DataFrame with raw data
            
        Returns:
            Cleaned DataFrame
        """
        df = df.copy()
        
        # Standardize column names
        df.columns = [self.standardize_property_name(col) for col in df.columns]
        
        # Clean numeric columns
        numeric_columns = ['density', 'melting_point', 'boiling_point', 'molecular_weight']
        
        for col in numeric_columns:
            if col in df.columns:
                # Handle ranges first
                df[col] = df[col].apply(
                    lambda x: self.handle_range(str(x)) if pd.notna(x) else None
                )
                
                # Convert units if needed
                df[col] = df[col].apply(
                    lambda x: self.clean_units(str(x)) if pd.notna(x) and isinstance(x, str) else x
                )
        
        # Validate each row
        validation_status = []
        
        for idx, row in df.iterrows():
            errors = []
            
            # Validate chemical formula
            if 'chemical_formula' in df.columns:
                result = self.validate_chemical_formula(row.get('chemical_formula'))
                if not result.is_valid:
                    errors.append(result.error_type)
                    self.validation_errors[result.error_type] = \
                        self.validation_errors.get(result.error_type, 0) + 1
            
            # Validate numeric fields
            validations = [
                ('density', self.validate_density),
                ('melting_point', self.validate_melting_point),
                ('boiling_point', self.validate_boiling_point),
                ('molecular_weight', self.validate_molecular_weight),
            ]
            
            for col, validator_func in validations:
                if col in df.columns:
                    result = validator_func(row.get(col))
                    if not result.is_valid:
                        errors.append(result.error_type)
                        self.validation_errors[result.error_type] = \
                            self.validation_errors.get(result.error_type, 0) + 1
                    elif result.cleaned_value is not None:
                        df.at[idx, col] = result.cleaned_value
            
            # Set validation status
            if len(errors) == 0:
                validation_status.append('valid')
            elif 'missing_data' in errors and len(errors) == 1:
                validation_status.append('incomplete')
            else:
                validation_status.append('invalid')
        
        df['validation_status'] = validation_status
        
        return df
    
    def calculate_quality_metrics(self, df: pd.DataFrame) -> QualityMetrics:
        """
        Calculate comprehensive quality metrics for the dataset.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            QualityMetrics object
        """
        total_records = len(df)
        
        # Calculate completeness for each property
        completeness = {}
        property_columns = [
            'name', 'chemical_formula', 'cas_number', 'density',
            'melting_point', 'boiling_point', 'molecular_weight'
        ]
        
        for col in property_columns:
            if col in df.columns:
                non_null_count = df[col].notna().sum()
                completeness[col] = (non_null_count / total_records) * 100
            else:
                completeness[col] = 0.0
        
        # Calculate quality scores per record
        quality_scores = []
        for idx, row in df.iterrows():
            score = 0
            max_score = len(property_columns)
            
            for col in property_columns:
                if col in df.columns and pd.notna(row.get(col)) and row.get(col) != '':
                    score += 1
            
            quality_scores.append((score / max_score) * 100)
        
        # Summary statistics for numeric properties
        summary_stats = {}
        numeric_columns = ['density', 'melting_point', 'boiling_point', 'molecular_weight']
        
        for col in numeric_columns:
            if col in df.columns:
                numeric_data = pd.to_numeric(df[col], errors='coerce')
                summary_stats[col] = {
                    'mean': numeric_data.mean(),
                    'median': numeric_data.median(),
                    'std': numeric_data.std(),
                    'min': numeric_data.min(),
                    'max': numeric_data.max(),
                    'count': numeric_data.notna().sum()
                }
        
        return QualityMetrics(
            total_records=total_records,
            completeness=completeness,
            validation_errors=self.validation_errors.copy(),
            quality_scores=quality_scores,
            summary_stats=summary_stats
        )


def generate_quality_report(
    metrics: QualityMetrics,
    output_file: str = "reports/data_quality_report.md"
) -> None:
    """
    Generate a comprehensive data quality report.
    
    Args:
        metrics: QualityMetrics object
        output_file: Path to output report file
    """
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    
    report_lines = [
        "# Data Quality Report\n",
        "## Overview\n",
        f"- **Total Records**: {metrics.total_records}",
        f"- **Average Quality Score**: {sum(metrics.quality_scores) / len(metrics.quality_scores):.2f}%",
        "\n",
        "## Completeness Analysis\n",
        "Percentage of non-null values for each property:\n",
        "| Property | Completeness (%) |\n",
        "|----------|------------------|\n"
    ]
    
    for prop, completeness in metrics.completeness.items():
        report_lines.append(f"| {prop} | {completeness:.2f}% |\n")
    
    report_lines.extend([
        "\n",
        "## Validation Errors\n",
        "Count of validation failures by type:\n",
        "| Error Type | Count |\n",
        "|------------|-------|\n"
    ])
    
    for error_type, count in metrics.validation_errors.items():
        report_lines.append(f"| {error_type} | {count} |\n")
    
    report_lines.extend([
        "\n",
        "## Quality Score Distribution\n",
        f"- **Minimum**: {min(metrics.quality_scores):.2f}%",
        f"- **Maximum**: {max(metrics.quality_scores):.2f}%",
        f"- **Mean**: {sum(metrics.quality_scores) / len(metrics.quality_scores):.2f}%",
        f"- **Median**: {sorted(metrics.quality_scores)[len(metrics.quality_scores) // 2]:.2f}%",
        "\n",
        "## Summary Statistics\n"
    ])
    
    for prop, stats in metrics.summary_stats.items():
        report_lines.extend([
            f"### {prop.replace('_', ' ').title()}\n",
            f"- **Count**: {stats['count']}",
            f"- **Mean**: {stats['mean']:.2f}",
            f"- **Median**: {stats['median']:.2f}",
            f"- **Std Dev**: {stats['std']:.2f}",
            f"- **Min**: {stats['min']:.2f}",
            f"- **Max**: {stats['max']:.2f}",
            "\n"
        ])
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.writelines(report_lines)
    
    logger.info(f"Quality report saved to {output_file}")


def main():
    """Main function to run validation and cleaning."""
    input_file = "data/raw_data.csv"
    output_file = "data/cleaned_data.csv"
    
    if not Path(input_file).exists():
        logger.error(f"Input file not found: {input_file}")
        return
    
    logger.info(f"Loading data from {input_file}")
    df = pd.read_csv(input_file)
    
    logger.info("Validating and cleaning data...")
    validator = DataValidator()
    cleaned_df = validator.validate_and_clean_dataframe(df)
    
    logger.info("Calculating quality metrics...")
    metrics = validator.calculate_quality_metrics(cleaned_df)
    
    logger.info(f"Saving cleaned data to {output_file}")
    cleaned_df.to_csv(output_file, index=False)
    
    logger.info("Generating quality report...")
    generate_quality_report(metrics)
    
    print(f"\nValidation complete!")
    print(f"Cleaned data saved to {output_file}")
    print(f"Quality report saved to reports/data_quality_report.md")
    print(f"\nSummary:")
    print(f"  Total records: {metrics.total_records}")
    print(f"  Average quality score: {sum(metrics.quality_scores) / len(metrics.quality_scores):.2f}%")


if __name__ == "__main__":
    main()

