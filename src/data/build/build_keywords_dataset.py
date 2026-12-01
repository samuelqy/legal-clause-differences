"""
Build keywords dataset from category configuration Excel.

This script:
1. Loads keywords from keywords_category_2_mapping sheet
2. Filters out rows with empty keywords
3. Keeps keyword and all 4 category levels
4. Uploads to HuggingFace as <HF_USERNAME>/keywords (set the HF_USERNAME env
   var; requires an HF token with
   write access, e.g. via `huggingface-cli login` or the HF_TOKEN env var)

Usage:
    python3 -m data.build.build_keywords_dataset
"""

import os

import pandas as pd
from datasets import Dataset

from ..paths import DATA_ROOT

KEYWORDS_EXCEL_PATH = DATA_ROOT / "raw" / "category_configuration_09-08-2022_08-08-01.xlsx"


def main():
    # Load keywords sheet
    print("Loading keywords from Excel...")
    df = pd.read_excel(
        str(KEYWORDS_EXCEL_PATH),
        sheet_name='keywords_category_2_mapping'
    )

    # Filter out rows where keyword is empty
    df_filtered = df[df['Keyword'].notna() & (df['Keyword'].str.strip() != '')]

    print(f"Total rows: {len(df)}")
    print(f"Rows with keyword: {len(df_filtered)}")

    # Select and rename columns
    df_out = df_filtered[['Keyword', 'Category 1', 'Category 2', 'Category 3', 'Category 4']].copy()
    df_out.columns = ['keyword', 'category_1', 'category_2', 'category_3', 'category_4']

    # Fill NaN with empty string
    df_out = df_out.fillna('')

    # Create dataset
    dataset = Dataset.from_pandas(df_out, preserve_index=False)

    print(f"\nDataset structure:")
    print(dataset)

    print(f"\nSample:")
    for i in range(5):
        row = dataset[i]
        print(f"  {row['keyword']} -> {row['category_1']} > {row['category_2']} > {row['category_3']} > {row['category_4']}")

    # Push to HuggingFace
    print("\nPushing to HuggingFace...")
    dataset.push_to_hub(f"{os.environ['HF_USERNAME']}/keywords")
    print("Done!")


if __name__ == "__main__":
    main()
