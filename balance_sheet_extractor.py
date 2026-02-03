#!/usr/bin/env python3
"""
Direct Balance Sheet Extractor Script
Extracts data from balance sheet documents and outputs JSON result.
"""

import json
import sys
from google.cloud import documentai_v1 as documentai
import config


# TODO: Update this with your balance sheet processor ID
BALANCE_SHEET_EXTRACTOR_ID = "c48210bc51cdcd5"


def extract_balance_sheet(file_path):
    """
    Extract fields from balance sheet document using custom processor.
    Returns dict of extracted key-value pairs.
    """
    # Use EU endpoint if location is eu
    client_options = None
    if config.LOCATION == "eu":
        client_options = {"api_endpoint": "eu-documentai.googleapis.com"}
    
    client = documentai.DocumentProcessorServiceClient(client_options=client_options)
    
    # Read file
    with open(file_path, "rb") as f:
        file_content = f.read()
    
    # Determine mime type
    mime_type = "application/pdf"
    if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        mime_type = "image/jpeg"
    elif file_path.lower().endswith(".tiff"):
        mime_type = "image/tiff"
    
    # Build processor name
    processor_name = client.processor_path(
        config.PROJECT_ID,
        config.LOCATION,
        BALANCE_SHEET_EXTRACTOR_ID
    )
    
    # Create request
    request = documentai.ProcessRequest(
        name=processor_name,
        raw_document=documentai.RawDocument(
            content=file_content,
            mime_type=mime_type
        )
    )
    
    # Process document
    result = client.process_document(request=request)
    document = result.document
    
    # Extract entities and store duplicates as lists
    extracted_data = {}
    
    for entity in document.entities:
        field_name = entity.type_
        field_value = entity.mention_text
        
        # Handle nested entities
        if entity.properties:
            nested_data = {}
            for prop in entity.properties:
                nested_data[prop.type_] = prop.mention_text
            
            # Store as list for duplicate fields
            if field_name in extracted_data:
                if isinstance(extracted_data[field_name], list):
                    extracted_data[field_name].append(nested_data)
                else:
                    extracted_data[field_name] = [extracted_data[field_name], nested_data]
            else:
                extracted_data[field_name] = nested_data
        else:
            # Store as list for duplicate fields
            if field_name in extracted_data:
                if isinstance(extracted_data[field_name], list):
                    extracted_data[field_name].append(field_value)
                else:
                    extracted_data[field_name] = [extracted_data[field_name], field_value]
            else:
                extracted_data[field_name] = field_value
    
    return extracted_data


def main():
    if len(sys.argv) < 2:
        print("Usage: python balance_sheet_extractor.py <file_path>")
        print("Example: python balance_sheet_extractor.py input_documents/balance_sheet.pdf")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    print(f"Processing balance sheet: {file_path}")
    print(f"Using processor ID: {BALANCE_SHEET_EXTRACTOR_ID}")
    print("-" * 60)
    
    # Extract data
    extracted_data = extract_balance_sheet(file_path)
    
    # Output JSON
    json_output = json.dumps(extracted_data, indent=2, ensure_ascii=False)
    print(json_output)
    
    print("-" * 60)
    print(f"Extracted {len(extracted_data)} fields")


if __name__ == "__main__":
    main()
