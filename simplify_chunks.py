#!/usr/bin/env python3
"""
Simplify CSV files by cleaning HTML content and formatting.

This utility processes CSV files containing Q&A pairs, removing HTML tags
and cleaning up text for use with the RAG system.

Usage:
    # Process a single file
    python simplify_chunks.py input.csv output.csv

    # Process all CSV files in a directory
    python simplify_chunks.py --dir data/raw/ --output-dir data/simplified/
"""

import csv
import re
import html
import argparse
import os
from pathlib import Path


def clean_text(text):
    """Remove HTML tags and clean up text for RAG DB"""
    # Decode HTML entities
    text = html.unescape(text)

    # Remove HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)

    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)

    # Remove extra whitespace
    text = text.strip()

    return text


def simplify_csv(input_file, output_file):
    """Simplify CSV file by cleaning HTML and formatting"""
    with open(input_file, 'r', encoding='utf-8') as infile:
        reader = csv.DictReader(infile)

        rows = []
        for row in reader:
            cleaned_row = {
                'question': clean_text(row['question']),
                'answer': clean_text(row['answer'])
            }
            rows.append(cleaned_row)

    with open(output_file, 'w', encoding='utf-8', newline='') as outfile:
        writer = csv.DictWriter(outfile, fieldnames=['question', 'answer'])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Simplified {input_file} -> {output_file}")
    return len(rows)


def process_directory(input_dir, output_dir):
    """Process all CSV files in a directory"""
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    # Create output directory if it doesn't exist
    output_path.mkdir(parents=True, exist_ok=True)

    csv_files = list(input_path.glob('*.csv'))
    if not csv_files:
        print(f"No CSV files found in {input_dir}")
        return

    total_rows = 0
    for csv_file in csv_files:
        output_file = output_path / f"{csv_file.stem}-simplified.csv"
        total_rows += simplify_csv(str(csv_file), str(output_file))

    print(f"\nProcessed {len(csv_files)} file(s), {total_rows} total rows")


def main():
    parser = argparse.ArgumentParser(
        description='Simplify CSV files by cleaning HTML content'
    )
    parser.add_argument('input', nargs='?', help='Input CSV file')
    parser.add_argument('output', nargs='?', help='Output CSV file')
    parser.add_argument('--dir', help='Input directory containing CSV files')
    parser.add_argument('--output-dir', help='Output directory for simplified files')

    args = parser.parse_args()

    if args.dir:
        # Directory mode
        output_dir = args.output_dir or os.path.join(args.dir, 'simplified')
        process_directory(args.dir, output_dir)
    elif args.input and args.output:
        # Single file mode
        simplify_csv(args.input, args.output)
    else:
        parser.print_help()
        print("\nExamples:")
        print("  python simplify_chunks.py raw_data.csv cleaned_data.csv")
        print("  python simplify_chunks.py --dir data/raw/ --output-dir data/simplified/")


if __name__ == '__main__':
    main()
