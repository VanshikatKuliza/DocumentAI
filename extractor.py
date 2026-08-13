from google.cloud import documentai_v1 as documentai
import config
from typing import Optional, Tuple, Dict


def extract_nested_properties(entity, depth=0, max_depth=3):
    """
    Recursively extract nested properties from an entity.
    Handles multi-level nesting (e.g., GSTR-3B with 3 levels).
    Handles duplicate properties as arrays (e.g., DPD table entries).
    """
    if depth >= max_depth or not entity.properties:
        return entity.mention_text
    
    nested_data = {}
    for prop in entity.properties:
        field_name = prop.type_
        
        if prop.properties:
            # Recursively handle deeper nesting
            nested_value = extract_nested_properties(prop, depth + 1, max_depth)
            
            # Handle duplicate fields (store as list)
            if field_name in nested_data:
                if isinstance(nested_data[field_name], list):
                    nested_data[field_name].append(nested_value)
                else:
                    nested_data[field_name] = [nested_data[field_name], nested_value]
            else:
                nested_data[field_name] = nested_value
        else:
            field_value = prop.mention_text
            
            # Handle duplicate fields (store as list)
            if field_name in nested_data:
                if isinstance(nested_data[field_name], list):
                    nested_data[field_name].append(field_value)
                else:
                    nested_data[field_name] = [nested_data[field_name], field_value]
            else:
                nested_data[field_name] = field_value
    
    return nested_data


def extract_fields(processor_id, file_path, document_type=None, file_content=None, start_page=None, end_page=None):
    """
    Extract fields from document using specified processor.
    Works for both custom and prebuilt extractors.
    Returns dict of extracted key-value pairs.
    
    For CIBIL documents: stores duplicate fields as lists
    For GSTR-3B: handles 3-level nested structure
    For Financial Statements: supports page range extraction
    For other documents: uses key-value pairs (last value wins for duplicates)
    
    Args:
        processor_id: Document AI processor ID
        file_path: Path to the document file
        document_type: Type of document (optional, for special handling)
        file_content: Pre-loaded file content (optional, for page range extraction)
        start_page: Starting page number (0-indexed, optional)
        end_page: Ending page number (0-indexed, optional)
    """
    # Use EU endpoint if location is eu
    client_options = None
    if config.LOCATION == "eu":
        client_options = {"api_endpoint": "eu-documentai.googleapis.com"}
    
    client = documentai.DocumentProcessorServiceClient(client_options=client_options)
    
    # Read file if content not provided
    if file_content is None:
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
        processor_id
    )
    
    # Create process options for page range if specified
    process_options = None
    if start_page is not None and end_page is not None:
        # Create individual page selector with page numbers (1-indexed)
        page_numbers = list(range(start_page + 1, end_page + 2))  # +1 for 1-indexing, +2 for inclusive end
        process_options = documentai.ProcessOptions(
            individual_page_selector=documentai.ProcessOptions.IndividualPageSelector(
                pages=page_numbers
            )
        )
        print(f"  → Processing pages {start_page + 1}-{end_page + 1}")
    
    # Create request
    request = documentai.ProcessRequest(
        name=processor_name,
        raw_document=documentai.RawDocument(
            content=file_content,
            mime_type=mime_type
        )
    )
    
    # Add process options if page range specified
    if process_options:
        request.process_options = process_options
    
    # Process document
    result = client.process_document(request=request)
    document = result.document
    
    # Check document type for special handling
    is_cibil = document_type and ("cibil" in document_type.lower() or document_type == "Cibil")
    is_gstr3b = document_type and ("gstr" in document_type.lower() or "GSTR" in document_type)
    is_financial = document_type and "financial" in document_type.lower()
    is_itr6 = document_type and "itr" in document_type.lower()
    is_application_form = document_type and "application" in document_type.lower()
    
    # Extract entities as key-value pairs
    extracted_data = {}
    
    for entity in document.entities:
        field_name = entity.type_
        field_value = entity.mention_text
        
        # Handle nested entities
        if entity.properties:
            if is_gstr3b or is_financial or is_itr6:
                # GSTR-3B, Financial Statements, and ITR-6: Handle 3-level nested structure
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                
                # For financial statements and ITR-6, handle duplicate line items (store as list)
                if (is_financial or is_itr6) and field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            elif is_cibil or is_application_form:
                # CIBIL and Application Form: Handle nested structure including tables
                # Use recursive extraction for proper nested array handling
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                
                # Store as list for duplicate fields (like multiple guarantors, accounts, etc.)
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            else:
                # Other documents: Use key-value pair (last value wins)
                nested_data = {}
                for prop in entity.properties:
                    nested_data[prop.type_] = prop.mention_text
                extracted_data[field_name] = nested_data
        else:
            if is_cibil or is_application_form:
                # CIBIL and Application Form: Store as list for duplicate fields
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(field_value)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], field_value]
                else:
                    extracted_data[field_name] = field_value
            else:
                # Other documents: Use key-value pair (last value wins)
                extracted_data[field_name] = field_value
    
    mode = "ITR-6" if is_itr6 else ("Financial" if is_financial else ("GSTR-3B" if is_gstr3b else ("CIBIL" if is_cibil else ("Application Form" if is_application_form else "standard"))))
    print(f"Extracted {len(extracted_data)} fields (mode: {mode})")
    return extracted_data


def extract_bboxes(processor_id, file_path, document_type=None):
    """
    Call Document AI with the same RawDocument as extract_fields, but return
    only per-field bounding boxes (normalized_vertices or vertices).

    Used by /process?include_bboxes=true and /process-with-webhook?include_bboxes=true.
    Financial-statement types are skipped (multi-split pipeline; no single-pass geometry).
    Returns: Dict[field_name, {"page": int, "normalized_vertices": [...]} | list of same]
    """
    if document_type and "financial" in document_type.lower():
        return {}

    client_options = None
    if config.LOCATION == "eu":
        client_options = {"api_endpoint": "eu-documentai.googleapis.com"}
    client = documentai.DocumentProcessorServiceClient(client_options=client_options)

    with open(file_path, "rb") as f:
        file_content = f.read()

    mime_type = "application/pdf"
    if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        mime_type = "image/jpeg"
    elif file_path.lower().endswith(".tiff"):
        mime_type = "image/tiff"

    processor_name = client.processor_path(config.PROJECT_ID, config.LOCATION, processor_id)
    request = documentai.ProcessRequest(
        name=processor_name,
        raw_document=documentai.RawDocument(content=file_content, mime_type=mime_type),
    )
    document = client.process_document(request=request).document

    bboxes = {}
    for entity in document.entities:
        bbox = _bbox_from_entity(entity)
        if bbox:
            _store_bbox(bboxes, entity.type_, bbox)
        if entity.properties:
            for prop in entity.properties:
                prop_bbox = _bbox_from_entity(prop)
                if prop_bbox:
                    _store_bbox(bboxes, prop.type_, prop_bbox)

    print(f"BBoxes collected: {len(bboxes)} fields")
    return bboxes


def _bbox_from_entity(entity):
    if not entity.page_anchor or not entity.page_anchor.page_refs:
        return None
    ref = entity.page_anchor.page_refs[0]
    bbox = {"page": ref.page}
    if ref.bounding_poly and ref.bounding_poly.normalized_vertices:
        bbox["normalized_vertices"] = [
            {"x": v.x, "y": v.y} for v in ref.bounding_poly.normalized_vertices
        ]
    elif ref.bounding_poly and ref.bounding_poly.vertices:
        bbox["vertices"] = [{"x": v.x, "y": v.y} for v in ref.bounding_poly.vertices]
    else:
        return None
    return bbox


def _store_bbox(bboxes, field_name, bbox):
    if field_name in bboxes:
        if isinstance(bboxes[field_name], list):
            bboxes[field_name].append(bbox)
        else:
            bboxes[field_name] = [bboxes[field_name], bbox]
    else:
        bboxes[field_name] = bbox


def split_and_extract_financial_statement(file_path):
    """
    Split financial statement PDF and extract each section separately.
    
    Process:
    1. Use document splitter to identify sections and page ranges
    2. Extract each section using its specific processor with only relevant pages
    3. Return combined results
    
    Returns:
        Dict with sections and their extracted data
    """
    print("\n[Financial Statement - Split & Extract]")
    print("="*60)
    
    # Step 1: Split document to get page ranges
    print("\n[1/2] Splitting financial statement...")
    sections, file_content = _split_financial_document(file_path)
    
    if not sections:
        return {
            "status": "error",
            "message": "No sections found in financial statement"
        }
    
    # Step 2: Extract each section with page ranges
    print("\n[2/2] Extracting sections...")
    results = {}
    
    # Map section names to processor IDs
    section_processors = {
        "balance_sheet": config.BALANCE_SHEET_EXTRACTOR_ID,
        "cash_flow_statement": config.CASH_FLOW_EXTRACTOR_ID,
        "Consolidated_statement_of_profit_and_loss": config.PROFIT_LOSS_EXTRACTOR_ID,
        "itr6": config.ITR6_EXTRACTOR_ID,
        "ITR6": config.ITR6_EXTRACTOR_ID,
        "ITR-6": config.ITR6_EXTRACTOR_ID,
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
        
        # Extract section with page range
        try:
            print(f"\n  Extracting {section_name}...")
            extracted_data = extract_fields(
                processor_id=processor_id,
                file_path=file_path,
                document_type="financial_statement",
                file_content=file_content,
                start_page=section_info["start_page"],
                end_page=section_info["end_page"]
            )
            
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "extracted_fields": extracted_data
            }
            print(f"  ✓ Extracted {len(extracted_data)} fields from {section_name}")
        except Exception as e:
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "status": "error",
                "message": str(e)
            }
    
    print("\n✓ Financial statement processing completed")
    return results


def _split_financial_document(file_path) -> Tuple[Dict, bytes]:
    """
    Split financial statement using document splitter processor.
    
    Returns:
        Tuple of (sections dict, file_content bytes)
        sections dict format: {section_name: {start_page, end_page, page_count}}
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
    
    # Build processor name for splitter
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
            
            print(f"  Found {section_type}: pages {start_page + 1}-{end_page + 1}")
    
    return sections, file_content
