from google.cloud import documentai_v1 as documentai
import config
from extractor import extract_fields


def split_financial_statement(file_path):
    """
    Split financial statement using document splitter processor.
    Returns dict with page ranges for each section.
    """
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
        config.FINANCIAL_STATEMENT_SPLITTER_ID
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
    
    # Extract split information
    sections = {}
    
    for entity in document.entities:
        section_type = entity.type_
        
        # Get page range from entity
        if entity.page_anchor and entity.page_anchor.page_refs:
            page_refs = entity.page_anchor.page_refs
            start_page = page_refs[0].page
            end_page = page_refs[-1].page if len(page_refs) > 1 else start_page
            
            sections[section_type] = {
                "start_page": start_page,
                "end_page": end_page,
                "page_count": end_page - start_page + 1
            }
            
            print(f"Found {section_type}: pages {start_page + 1}-{end_page + 1}")
    
    return sections, file_content


def extract_financial_section(file_content, section_name, start_page, end_page, processor_id):
    """
    Extract data from a specific section of the financial statement.
    Handles 3-level nested structure for balance sheets and other financial statements.
    Sends only the specific pages to the extractor.
    """
    client_options = None
    if config.LOCATION == "eu":
        client_options = {"api_endpoint": "eu-documentai.googleapis.com"}
    
    client = documentai.DocumentProcessorServiceClient(client_options=client_options)
    
    # Build processor name
    processor_name = client.processor_path(
        config.PROJECT_ID,
        config.LOCATION,
        processor_id
    )
    
    # Create page range for individual page selector
    page_range = documentai.ProcessOptions.IndividualPageSelector.PageRange(
        start=start_page + 1,  # API uses 1-based indexing
        end=end_page + 1
    )
    
    # Create process options to send only specific pages
    process_options = documentai.ProcessOptions(
        individual_page_selector=documentai.ProcessOptions.IndividualPageSelector(
            pages=[page_range]
        )
    )
    
    # Create request with page selection
    request = documentai.ProcessRequest(
        name=processor_name,
        raw_document=documentai.RawDocument(
            content=file_content,
            mime_type="application/pdf"
        ),
        process_options=process_options
    )
    
    print(f"  → Processing pages {start_page + 1}-{end_page + 1} for {section_name}")
    
    # Process document
    result = client.process_document(request=request)
    document = result.document
    
    # Extract entities with 3-level nesting
    extracted_data = {}
    
    for entity in document.entities:
        field_name = entity.type_
        
        if entity.properties:
            # Use recursive extraction for nested properties (up to 3 levels)
            nested_data = extract_nested_properties_financial(entity, depth=0, max_depth=3)
            
            # Handle duplicate line items (store as list)
            if field_name in extracted_data:
                if isinstance(extracted_data[field_name], list):
                    extracted_data[field_name].append(nested_data)
                else:
                    extracted_data[field_name] = [extracted_data[field_name], nested_data]
            else:
                extracted_data[field_name] = nested_data
        else:
            extracted_data[field_name] = entity.mention_text
    
    print(f"  ✓ Extracted {len(extracted_data)} fields from {section_name}")
    return extracted_data


def extract_nested_properties_financial(entity, depth=0, max_depth=3):
    """
    Recursively extract nested properties for financial statements.
    """
    if depth >= max_depth or not entity.properties:
        return entity.mention_text
    
    nested_data = {}
    for prop in entity.properties:
        if prop.properties:
            nested_data[prop.type_] = extract_nested_properties_financial(prop, depth + 1, max_depth)
        else:
            nested_data[prop.type_] = prop.mention_text
    
    return nested_data


def process_financial_statement(file_path):
    """
    Complete financial statement processing:
    1. Split document into sections
    2. Extract each section separately
    3. Return combined results
    """
    print("\n[Financial Statement Processing]")
    print("="*60)
    
    # Step 1: Split document
    print("\n[1/2] Splitting financial statement...")
    sections, file_content = split_financial_statement(file_path)
    
    if not sections:
        return {
            "status": "error",
            "message": "No sections found in financial statement"
        }
    
    # Step 2: Extract each section
    print("\n[2/2] Extracting sections...")
    results = {}
    
    # Map section names to processor IDs
    section_processors = {
        "balance_sheet": config.BALANCE_SHEET_EXTRACTOR_ID,
        "cash_flow_statement": config.CASH_FLOW_EXTRACTOR_ID,
        "Consolidated_statement_of_profit_and_loss": config.PROFIT_LOSS_EXTRACTOR_ID,
    }
    
    for section_name, section_info in sections.items():
        # Skip notes section
        if section_name.lower() == "notes":
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "extracted": False,
                "note": "Notes section not extracted"
            }
            continue
        
        # Get processor ID for this section
        processor_id = section_processors.get(section_name)
        
        if not processor_id:
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "status": "error",
                "message": "No processor configured for this section"
            }
            continue
        
        # Extract section
        try:
            extracted_data = extract_financial_section(
                file_content,
                section_name,
                section_info["start_page"],
                section_info["end_page"],
                processor_id
            )
            
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "extracted_fields": extracted_data
            }
        except Exception as e:
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "status": "error",
                "message": str(e)
            }
    
    print("\n✓ Financial statement processing completed")
    return results
