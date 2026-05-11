#!/usr/bin/env python3
"""
Test script for table extractor improvements.
"""

import sys
import os

# Add the project root to the path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from pathlib import Path

# Patch the problematic __init__.py imports
import useit_ai_run.node_handler.functional_nodes.tool_use.tools.doc_extract.core.pipeline as pipeline_module

PDFPipeline = pipeline_module.PDFPipeline
PipelineConfig = pipeline_module.PipelineConfig


def test_table_extraction(pdf_path: str, output_dir: str):
    """Test table extraction on a PDF file."""
    print(f"\n{'='*60}")
    print(f"Testing table extraction on: {pdf_path}")
    print(f"Output directory: {output_dir}")
    print(f"{'='*60}\n")
    
    # Create pipeline config
    config = PipelineConfig(
        output_dir=Path(output_dir),
        dpi=200,
        image_format="png",
        extract_tables=True,
    )
    
    # Create pipeline
    pipeline = PDFPipeline(config)
    
    # Process the PDF
    result = pipeline.process(pdf_path=Path(pdf_path))
    
    # Print results
    print(f"\n{'='*60}")
    print("RESULTS")
    print(f"{'='*60}")
    print(f"Total pages: {result.total_pages}")
    print(f"Pages processed: {result.pages_processed}")
    print(f"Total figures: {len(result.figures_extracted)}")
    print(f"Total tables: {len(result.tables_extracted)}")
    print(f"Output directory: {result.output_dir}")
    print(f"Markdown file: {result.markdown_path}")
    
    if result.figures_extracted:
        print(f"\nFigures extracted:")
        for fig in result.figures_extracted:
            img_path = getattr(fig, 'image_path', 'N/A')
            print(f"  - {fig.label} (page {fig.page_number}): {img_path}")
    
    if result.tables_extracted:
        print(f"\nTables extracted:")
        for tbl in result.tables_extracted:
            img_path = getattr(tbl, 'image_path', 'N/A')
            print(f"  - {tbl.label} (page {tbl.page_number}): {img_path}")
    
    print(f"\n{'='*60}")
    print("Test completed!")
    print(f"{'='*60}\n")
    
    return result


if __name__ == "__main__":
    # Default test PDF
    test_pdf = "tests/2112.10752v2.pdf"
    output_dir = "test_table_output/2112_10752v2_new"
    
    # Allow command line arguments
    if len(sys.argv) > 1:
        test_pdf = sys.argv[1]
    if len(sys.argv) > 2:
        output_dir = sys.argv[2]
    
    # Check if PDF exists
    if not os.path.exists(test_pdf):
        print(f"Error: PDF file not found: {test_pdf}")
        sys.exit(1)
    
    # Run test
    test_table_extraction(test_pdf, output_dir)
