from google.cloud import documentai_v1 as documentai
import config


def extract_fields(processor_id, file_path):
    """
    Extract fields from document using specified processor.
    Works for both custom and prebuilt extractors.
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
        processor_id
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
    
    # Extract entities as key-value pairs
    extracted_data = {}
    
    for entity in document.entities:
        field_name = entity.type_
        field_value = entity.mention_text
        
        # Handle nested entities
        if entity.properties:
            nested_data = {}
            for prop in entity.properties:
                nested_data[prop.type_] = prop.mention_text
            extracted_data[field_name] = nested_data
        else:
            extracted_data[field_name] = field_value
    
    print(f"Extracted {len(extracted_data)} fields")
    return extracted_data
