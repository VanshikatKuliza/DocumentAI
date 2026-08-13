"""
FastAPI application for document processing API
Deploy to GCP Cloud Run
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, HttpUrl
from typing import Optional
import tempfile
import os
import requests
from pipeline import process_document
from webhook_pipeline import process_document_with_webhooks, extract_document_with_webhooks

app = FastAPI(
    title="Document Processing API",
    description="API for classifying and extracting data from Indian documents",
    version="1.0.0"
)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Document Processing API",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "services": {
            "api": "running",
            "document_ai": "connected"
        }
    }


class ProcessRequest(BaseModel):
    """Request model for document processing with webhook"""
    webhook_url: Optional[str] = None


@app.post("/process")
async def process_document_endpoint(
    file: UploadFile = File(...),
    include_bboxes: bool = False,
):
    """
    Process a document: classify and extract fields.

    Optional query param: include_bboxes=true adds bounding_boxes to the response.
    """
    # Validate file type
    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: PDF, PNG, JPG, TIFF"
        )
    
    # Create temporary file
    try:
        # Read file content
        content = await file.read()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name
        
        # Process document
        result = process_document(tmp_file_path)

        if include_bboxes and result.get("status") == "success":
            from extractor import extract_bboxes
            from router import route_to_extractor
            document_type = result.get("document_type", "")
            processor_id = route_to_extractor(document_type)
            if processor_id:
                try:
                    result["bounding_boxes"] = extract_bboxes(processor_id, tmp_file_path, document_type)
                except Exception as bbox_err:
                    print(f"Warning: bounding box extraction failed: {bbox_err}")
                    result["bounding_boxes"] = {}
        
        # Clean up temporary file
        os.unlink(tmp_file_path)
        
        # Return result
        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))
        
        return JSONResponse(content=result)
    
    except Exception as e:
        # Clean up on error
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process-with-webhook")
async def process_with_webhook_endpoint(
    webhook_url: str,
    file: UploadFile = File(...),
    include_bboxes: bool = False,
):
    """
    Process a document with webhook notifications for status updates.

    Optional query param: include_bboxes=true adds bounding_boxes to the response.
    """
    # Validate file type
    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: PDF, PNG, JPG, TIFF"
        )
    
    # Validate webhook URL
    if not webhook_url or not webhook_url.startswith(('http://', 'https://')):
        raise HTTPException(
            status_code=400,
            detail="Valid webhook_url is required (must start with http:// or https://)"
        )
    
    # Create temporary file
    try:
        # Read file content
        content = await file.read()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name
        
        # Process document with webhooks
        result = process_document_with_webhooks(tmp_file_path, webhook_url)

        if include_bboxes and result.get("status") == "success":
            from extractor import extract_bboxes
            from router import route_to_extractor
            document_type = result.get("document_type", "")
            processor_id = route_to_extractor(document_type)
            if processor_id:
                try:
                    result["bounding_boxes"] = extract_bboxes(processor_id, tmp_file_path, document_type)
                except Exception as bbox_err:
                    print(f"Warning: bounding box extraction failed: {bbox_err}")
                    result["bounding_boxes"] = {}
        
        # Clean up temporary file
        os.unlink(tmp_file_path)
        
        # Return result
        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))
        
        return JSONResponse(content=result)
    
    except Exception as e:
        # Clean up on error
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/extract")
async def extract_only(document_type: str, file: UploadFile = File(...)):
    """
    Only extract fields from a document (no classification)
    
    Accepts: PDF, PNG, JPG, JPEG, TIFF
    Query param: document_type (e.g. GST_Certificate, Pan-Card, AadharCard-front)
    Returns: Extracted fields
    """
    from router import route_to_extractor
    from extractor import extract_fields

    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: PDF, PNG, JPG, TIFF")

    processor_id = route_to_extractor(document_type)
    if not processor_id:
        raise HTTPException(status_code=400, detail=f"No processor found for document_type: {document_type}")

    try:
        content = await file.read()
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name

        extracted_data = extract_fields(processor_id, tmp_file_path, document_type)
        os.unlink(tmp_file_path)

        return JSONResponse(content={
            "status": "success",
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_data
        })

    except Exception as e:
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/extract-with-webhook")
async def extract_with_webhook_endpoint(
    document_type: str,
    webhook_url: str,
    file: UploadFile = File(...)
):
    """
    Extract fields only (no classification) with webhook status updates

    Webhook events sent:
    - extraction_in_progress
    - extraction_completed
    - extraction_failed

    Accepts: PDF, PNG, JPG, JPEG, TIFF
    Query params:
      - document_type (e.g. GST_Certificate, Pan-Card, AadharCard-front)
      - webhook_url (URL to receive status updates)
    Returns: Extracted fields
    """
    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: PDF, PNG, JPG, TIFF"
        )

    if not webhook_url or not webhook_url.startswith(('http://', 'https://')):
        raise HTTPException(
            status_code=400,
            detail="Valid webhook_url is required (must start with http:// or https://)"
        )

    if not document_type:
        raise HTTPException(
            status_code=400,
            detail="document_type is required"
        )

    try:
        content = await file.read()

        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name

        result = extract_document_with_webhooks(tmp_file_path, document_type, webhook_url)

        os.unlink(tmp_file_path)

        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass

        raise HTTPException(status_code=500, detail=str(e))


@app.post("/classify")
async def classify_only(file: UploadFile = File(...)):
    """
    Only classify document type (faster, no extraction)
    
    Accepts: PDF, PNG, JPG, JPEG, TIFF
    Returns: Document type only
    """
    from document_classifier import classify_document
    
    # Validate file type
    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: PDF, PNG, JPG, TIFF"
        )
    
    try:
        # Read file content
        content = await file.read()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name
        
        # Classify document
        document_type = classify_document(tmp_file_path)
        
        # Clean up
        os.unlink(tmp_file_path)
        
        if not document_type:
            raise HTTPException(status_code=422, detail="Classification failed")
        
        return {
            "document_type": document_type,
            "status": "success"
        }
    
    except Exception as e:
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process-batch")
async def process_batch(files: list[UploadFile] = File(...)):
    """
    Process multiple documents at once
    
    Accepts: Multiple PDF, PNG, JPG, JPEG, TIFF files
    Returns: Array of results for each document
    """
    results = []
    
    for file in files:
        try:
            # Validate file type
            allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]
            if file.content_type not in allowed_types:
                results.append({
                    "filename": file.filename,
                    "status": "error",
                    "message": "Invalid file type"
                })
                continue
            
            # Read and process
            content = await file.read()
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp_file:
                tmp_file.write(content)
                tmp_file_path = tmp_file.name
            
            # Process document
            result = process_document(tmp_file_path)
            result["filename"] = file.filename
            
            # Clean up
            os.unlink(tmp_file_path)
            
            results.append(result)
        
        except Exception as e:
            results.append({
                "filename": file.filename,
                "status": "error",
                "message": str(e)
            })
            
            if 'tmp_file_path' in locals():
                try:
                    os.unlink(tmp_file_path)
                except:
                    pass
    
    # Summary
    summary = {
        "total": len(files),
        "successful": sum(1 for r in results if r.get("status") == "success"),
        "failed": sum(1 for r in results if r.get("status") == "error"),
        "results": results
    }
    
    return summary


class S3DocumentRequest(BaseModel):
    """Request model for S3 document processing"""
    url: str
    document_type: str = "auto"  # Optional: specify type or auto-detect


class GCSDocumentRequest(BaseModel):
    """Request model for GCS document processing"""
    bucket: str
    file_path: str
    document_type: str = "auto"


@app.post("/process-from-url")
async def process_from_url(request: S3DocumentRequest):
    """
    Process a document from S3/HTTP URL
    
    Accepts: JSON with 'url' field pointing to document
    Returns: Extracted data
    
    Example:
    {
        "url": "https://my-bucket.s3.amazonaws.com/documents/pan.pdf"
    }
    """
    try:
        # Download file from URL
        response = requests.get(request.url, timeout=30)
        response.raise_for_status()
        
        # Determine file extension from URL or content-type
        content_type = response.headers.get('content-type', '')
        if 'pdf' in content_type or request.url.endswith('.pdf'):
            ext = '.pdf'
        elif 'png' in content_type or request.url.endswith('.png'):
            ext = '.png'
        elif 'jpeg' in content_type or 'jpg' in content_type or request.url.endswith(('.jpg', '.jpeg')):
            ext = '.jpg'
        elif 'tiff' in content_type or request.url.endswith('.tiff'):
            ext = '.tiff'
        else:
            raise HTTPException(status_code=400, detail="Unsupported file type. Use PDF, PNG, JPG, or TIFF")
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:
            tmp_file.write(response.content)
            tmp_file_path = tmp_file.name
        
        # Process document
        result = process_document(tmp_file_path)
        result["source_url"] = request.url
        
        # Clean up
        os.unlink(tmp_file_path)
        
        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))
        
        return JSONResponse(content=result)
    
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to download file: {str(e)}")
    except Exception as e:
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process-from-gcs")
async def process_from_gcs(request: GCSDocumentRequest):
    """
    Process a document from Google Cloud Storage
    
    Accepts: JSON with 'bucket' and 'file_path'
    Returns: Extracted data
    
    Example:
    {
        "bucket": "my-documents-bucket",
        "file_path": "uploads/pan-card.pdf"
    }
    """
    try:
        from google.cloud import storage
        
        # Download from GCS
        storage_client = storage.Client()
        bucket = storage_client.bucket(request.bucket)
        blob = bucket.blob(request.file_path)
        
        # Determine file extension
        ext = os.path.splitext(request.file_path)[1]
        if ext not in ['.pdf', '.png', '.jpg', '.jpeg', '.tiff']:
            raise HTTPException(status_code=400, detail="Unsupported file type")
        
        # Download to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp_file:
            blob.download_to_file(tmp_file)
            tmp_file_path = tmp_file.name
        
        # Process document
        result = process_document(tmp_file_path)
        result["source_bucket"] = request.bucket
        result["source_path"] = request.file_path
        
        # Clean up
        os.unlink(tmp_file_path)
        
        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))
        
        return JSONResponse(content=result)
    
    except Exception as e:
        if 'tmp_file_path' in locals():
            try:
                os.unlink(tmp_file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# URL-based pipeline endpoints (GCS staging + webhooks)
# ---------------------------------------------------------------------------

class UrlWebhookRequest(BaseModel):
    """S3/HTTP URL request with webhook (classification)."""
    url: str
    webhook_url: str


class UrlExtractWebhookRequest(BaseModel):
    """S3/HTTP URL request with webhook (extraction only)."""
    url: str
    document_type: str
    webhook_url: str


def _validate_webhook_url(webhook_url: str) -> None:
    if not webhook_url or not webhook_url.startswith(("http://", "https://")):
        raise HTTPException(
            status_code=400,
            detail="Valid webhook_url is required (must start with http:// or https://)",
        )


@app.post("/classify-from-url-with-webhook")
async def classify_from_url_with_webhook(request: UrlWebhookRequest):
    """
    Classification-only from an S3/HTTP URL.

    Stages the file in GCS, classifies via Document AI gcsDocument, sends webhooks.
    Existing /classify and /process-from-url are unchanged.

    Body: { "url": "https://...presigned...", "webhook_url": "https://..." }
    Webhook stages: classification (in_progress | completed | failed)
    Response: { status, document_type, source_url, ... }
    """
    import config as _config
    from gcs_staging import delete_staged_object, download_and_stage_url
    from gcs_url_webhook_pipeline import classify_from_gcs_with_webhooks

    _validate_webhook_url(request.webhook_url)

    staged_object = None
    try:
        gcs_uri, staged_object, mime_type = download_and_stage_url(request.url)
        result = classify_from_gcs_with_webhooks(
            gcs_uri=gcs_uri,
            mime_type=mime_type,
            webhook_url=request.webhook_url,
        )
        result["source_url"] = request.url

        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to download file: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if staged_object and _config.DELETE_AFTER_PROCESS:
            delete_staged_object(staged_object)


@app.post("/extract-from-url-with-webhook")
async def extract_from_url_with_webhook(request: UrlExtractWebhookRequest):
    """
    Extraction-only from an S3/HTTP URL (no classification).

    Stages the file in GCS, extracts via Document AI gcsDocument, sends webhooks.
    Existing /extract-with-webhook and /process-from-url are unchanged.

    Body: { "url": "https://...presigned...", "document_type": "AadharCard-front", "webhook_url": "https://..." }
    Webhook stages: extraction (in_progress | completed | failed)
    Response: { status, document_type, extracted_fields, source_url, ... }
    """
    import config as _config
    from gcs_staging import delete_staged_object, download_and_stage_url
    from gcs_url_webhook_pipeline import extract_from_gcs_with_webhooks

    _validate_webhook_url(request.webhook_url)

    if not request.document_type or request.document_type.strip().lower() == "auto":
        raise HTTPException(
            status_code=400,
            detail="document_type is required for extract-from-url-with-webhook (e.g. AadharCard-front)",
        )

    staged_object = None
    try:
        gcs_uri, staged_object, mime_type = download_and_stage_url(request.url)
        result = extract_from_gcs_with_webhooks(
            gcs_uri=gcs_uri,
            mime_type=mime_type,
            document_type=request.document_type,
            webhook_url=request.webhook_url,
        )
        result["source_url"] = request.url

        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to download file: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if staged_object and _config.DELETE_AFTER_PROCESS:
            delete_staged_object(staged_object)


@app.post("/extract-from-url-with-webhook-bboxes")
async def extract_from_url_with_webhook_bboxes(request: UrlExtractWebhookRequest):
    """
    Extraction-only from an S3/HTTP URL with per-field bounding boxes.

    Same flow as /extract-from-url-with-webhook, plus bounding_boxes in the response.

    Body: { "url": "https://...presigned...", "document_type": "AadharCard-front", "webhook_url": "https://..." }
    Response adds: "bounding_boxes": { "Name": { "page": 0, "normalized_vertices": [...] } }
    """
    import config as _config
    from gcs_staging import delete_staged_object, download_and_stage_url
    from gcs_url_webhook_pipeline import extract_from_gcs_with_webhooks_bboxes

    _validate_webhook_url(request.webhook_url)

    if not request.document_type or request.document_type.strip().lower() == "auto":
        raise HTTPException(
            status_code=400,
            detail="document_type is required (e.g. AadharCard-front)",
        )

    staged_object = None
    try:
        gcs_uri, staged_object, mime_type = download_and_stage_url(request.url)
        result = extract_from_gcs_with_webhooks_bboxes(
            gcs_uri=gcs_uri,
            mime_type=mime_type,
            document_type=request.document_type,
            webhook_url=request.webhook_url,
        )
        result["source_url"] = request.url

        if result.get("status") == "error":
            raise HTTPException(status_code=422, detail=result.get("message"))

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to download file: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if staged_object and _config.DELETE_AFTER_PROCESS:
            delete_staged_object(staged_object)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8083)
