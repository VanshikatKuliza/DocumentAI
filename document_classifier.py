from google.cloud import documentai_v1 as documentai
import config


def classify_document(file_path):
    """
    Classify document using custom classifier processor.
    Returns predicted document type as string.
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
    
    # Build processor name - pin to stable version
    processor_name = f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}/processors/{config.CLASSIFIER_PROCESSOR_ID}/processorVersions/stable"
    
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
    
    # Extract classification result
    if document.entities:
        document_type = document.entities[0].type_
        print(f"Classified as: {document_type}")
        return document_type
    
    print("Classification failed - no entities found")
    return None
