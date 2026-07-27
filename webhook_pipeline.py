"""
Enhanced pipeline with webhook support for status updates
Sends real-time updates during classification and extraction
"""
import json
import requests
from typing import Optional, Dict, Any
from datetime import datetime
from document_classifier import classify_document
from router import route_to_extractor
from extractor import extract_fields, split_and_extract_financial_statement


class WebhookNotifier:
    """Handles webhook notifications for pipeline status updates"""
    
    def __init__(self, webhook_url: Optional[str] = None):
        self.webhook_url = webhook_url
        self.enabled = webhook_url is not None
    
    def send(self, status: str, stage: str, data: Dict[Any, Any] = None):
        """Send webhook notification"""
        if not self.enabled:
            return
        
        payload = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "stage": stage,
            "status": status,
            "data": data or {}
        }
        
        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            print(f"✓ Webhook sent: {stage} - {status} (HTTP {response.status_code})")
        except Exception as e:
            print(f"✗ Webhook failed: {str(e)}")


def process_document_with_webhooks(file_path: str, webhook_url: Optional[str] = None):
    """
    Complete pipeline with webhook notifications at each stage.
    
    Webhook events:
    1. classification_in_progress
    2. classification_completed (with document_type)
    3. classification_failed
    4. extraction_in_progress
    5. extraction_completed (with extracted data)
    6. extraction_failed
    
    Returns dict with document type and extracted fields.
    """
    notifier = WebhookNotifier(webhook_url)
    
    print(f"\n{'='*60}")
    print(f"Processing: {file_path}")
    if webhook_url:
        print(f"Webhook: {webhook_url}")
    print(f"{'='*60}")
    
    # Step 1: Classification
    print("\n[1/3] Classifying document...")
    notifier.send("in_progress", "classification", {"file": file_path})
    
    try:
        document_type = classify_document(file_path)
        
        if not document_type:
            notifier.send("failed", "classification", {
                "file": file_path,
                "error": "Classification returned no result"
            })
            return {
                "file": file_path,
                "status": "error",
                "stage": "classification",
                "message": "Classification failed"
            }
        
        # Classification succeeded
        classification_result = {
            "file": file_path,
            "document_type": document_type
        }
        notifier.send("completed", "classification", classification_result)
        print(f"✓ Classification completed: {document_type}")
        
    except Exception as e:
        notifier.send("failed", "classification", {
            "file": file_path,
            "error": str(e)
        })
        return {
            "file": file_path,
            "status": "error",
            "stage": "classification",
            "message": f"Classification error: {str(e)}"
        }
    
    # Step 2: Check if this is a financial statement
    is_financial = "financial" in document_type.lower()
    
    if is_financial:
        # Special processing for financial statements
        print("\n[Financial Statement Detected - Using Split & Extract Pipeline]")
        notifier.send("in_progress", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "processing_type": "financial_statement_split"
        })
        
        try:
            extracted_data = split_and_extract_financial_statement(file_path)
            
            # Extraction succeeded
            extraction_result = {
                "file": file_path,
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "sections": extracted_data
            }
            notifier.send("completed", "extraction", extraction_result)
            print("✓ Financial statement extraction completed")
            
            # Build final result
            result = {
                "file": file_path,
                "status": "success",
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "sections": extracted_data
            }
            
            print("\n✓ Pipeline completed successfully")
            return result
            
        except Exception as e:
            notifier.send("failed", "extraction", {
                "file": file_path,
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "error": str(e)
            })
            return {
                "file": file_path,
                "status": "error",
                "stage": "extraction",
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "message": f"Financial statement extraction error: {str(e)}"
            }
    
    # Standard processing for other documents
    # Step 2: Routing
    print("\n[2/3] Routing to extractor...")
    processor_id = route_to_extractor(document_type)
    
    if not processor_id:
        notifier.send("failed", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "error": "No processor found for document type"
        })
        return {
            "file": file_path,
            "status": "error",
            "stage": "routing",
            "document_type": document_type,
            "message": "No processor found for document type"
        }
    
    # Step 3: Extraction
    print("\n[3/3] Extracting fields...")
    notifier.send("in_progress", "extraction", {
        "file": file_path,
        "document_type": document_type,
        "processor_id": processor_id
    })
    
    try:
        extracted_data = extract_fields(processor_id, file_path, document_type)
        
        # Extraction succeeded
        extraction_result = {
            "file": file_path,
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_data
        }
        notifier.send("completed", "extraction", extraction_result)
        print("✓ Extraction completed")
        
        # Build final result
        result = {
            "file": file_path,
            "status": "success",
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_data
        }
        
        print("\n✓ Pipeline completed successfully")
        return result
        
    except Exception as e:
        notifier.send("failed", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "processor_id": processor_id,
            "error": str(e)
        })
        return {
            "file": file_path,
            "status": "error",
            "stage": "extraction",
            "document_type": document_type,
            "processor_id": processor_id,
            "message": f"Extraction error: {str(e)}"
        }


def extract_document_with_webhooks(
    file_path: str,
    document_type: str,
    webhook_url: Optional[str] = None,
):
    """
    Extract-only pipeline with webhook notifications (no classification).

    Webhook events:
    1. extraction_in_progress
    2. extraction_completed (with extracted data)
    3. extraction_failed

    Returns dict with document type and extracted fields.
    """
    notifier = WebhookNotifier(webhook_url)

    print(f"\n{'='*60}")
    print(f"Extract-only: {file_path}")
    print(f"Document type: {document_type}")
    if webhook_url:
        print(f"Webhook: {webhook_url}")
    print(f"{'='*60}")

    is_financial = "financial" in document_type.lower()

    if is_financial:
        print("\n[Financial Statement Detected - Using Split & Extract Pipeline]")
        notifier.send("in_progress", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "processing_type": "financial_statement_split",
        })

        try:
            extracted_data = split_and_extract_financial_statement(file_path)

            extraction_result = {
                "file": file_path,
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "sections": extracted_data,
            }
            notifier.send("completed", "extraction", extraction_result)
            print("✓ Financial statement extraction completed")

            result = {
                "file": file_path,
                "status": "success",
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "sections": extracted_data,
            }

            print("\n✓ Extract-only pipeline completed successfully")
            return result

        except Exception as e:
            notifier.send("failed", "extraction", {
                "file": file_path,
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "error": str(e),
            })
            return {
                "file": file_path,
                "status": "error",
                "stage": "extraction",
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "message": f"Financial statement extraction error: {str(e)}",
            }

    print("\n[1/2] Routing to extractor...")
    processor_id = route_to_extractor(document_type)

    if not processor_id:
        notifier.send("failed", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "error": "No processor found for document type",
        })
        return {
            "file": file_path,
            "status": "error",
            "stage": "routing",
            "document_type": document_type,
            "message": "No processor found for document type",
        }

    print("\n[2/2] Extracting fields...")
    notifier.send("in_progress", "extraction", {
        "file": file_path,
        "document_type": document_type,
        "processor_id": processor_id,
    })

    try:
        extracted_data = extract_fields(processor_id, file_path, document_type)

        extraction_result = {
            "file": file_path,
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_data,
        }
        notifier.send("completed", "extraction", extraction_result)
        print("✓ Extraction completed")

        result = {
            "file": file_path,
            "status": "success",
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_data,
        }

        print("\n✓ Extract-only pipeline completed successfully")
        return result

    except Exception as e:
        notifier.send("failed", "extraction", {
            "file": file_path,
            "document_type": document_type,
            "processor_id": processor_id,
            "error": str(e),
        })
        return {
            "file": file_path,
            "status": "error",
            "stage": "extraction",
            "document_type": document_type,
            "processor_id": processor_id,
            "message": f"Extraction error: {str(e)}",
        }


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python webhook_pipeline.py <file_path> [webhook_url]")
        print("       python webhook_pipeline.py <file_path> --extract <document_type> [webhook_url]")
        sys.exit(1)
    
    file_path = sys.argv[1]

    if len(sys.argv) >= 4 and sys.argv[2] == "--extract":
        document_type = sys.argv[3]
        webhook_url = sys.argv[4] if len(sys.argv) > 4 else None
        result = extract_document_with_webhooks(file_path, document_type, webhook_url)
    else:
        webhook_url = sys.argv[2] if len(sys.argv) > 2 else None
        result = process_document_with_webhooks(file_path, webhook_url)
    
    print("\n" + "="*60)
    print("RESULT:")
    print("="*60)
    print(json.dumps(result, indent=2))
