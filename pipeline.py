import json
from document_classifier import classify_document
from router import route_to_extractor
from extractor import extract_fields


def process_document(file_path):
    """
    Complete pipeline: classification → routing → extraction.
    Returns dict with document type and extracted fields.
    """
    print(f"\n{'='*60}")
    print(f"Processing: {file_path}")
    print(f"{'='*60}")
    
    # Step 1: Classify
    print("\n[1/3] Classifying document...")
    document_type = classify_document(file_path)
    
    if not document_type:
        return {
            "file": file_path,
            "status": "error",
            "message": "Classification failed"
        }
    
    # Step 2: Route
    print("\n[2/3] Routing to extractor...")
    processor_id = route_to_extractor(document_type)
    
    if not processor_id:
        return {
            "file": file_path,
            "status": "error",
            "document_type": document_type,
            "message": "No processor found for document type"
        }
    
    # Step 3: Extract
    print("\n[3/3] Extracting fields...")
    extracted_data = extract_fields(processor_id, file_path)
    
    # Build result
    result = {
        "file": file_path,
        "status": "success",
        "document_type": document_type,
        "processor_id": processor_id,
        "extracted_fields": extracted_data
    }
    
    print("\n✓ Pipeline completed successfully")
    return result


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python pipeline.py <file_path>")
        sys.exit(1)
    
    file_path = sys.argv[1]
    result = process_document(file_path)
    
    print("\n" + "="*60)
    print("RESULT:")
    print("="*60)
    print(json.dumps(result, indent=2))
