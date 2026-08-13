"""
GCS-staged URL pipelines with webhooks (new APIs only).

Does not modify existing classifier/extractor/webhook_pipeline call paths.
Used by:
  POST /classify-from-url-with-webhook
  POST /extract-from-url-with-webhook
  POST /extract-from-url-with-webhook-bboxes
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

import requests
from google.cloud import documentai_v1 as documentai

import config
from extractor import extract_nested_properties
from router import route_to_extractor


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _client():
    client_options = None
    if config.LOCATION == "eu":
        client_options = {"api_endpoint": "eu-documentai.googleapis.com"}
    return documentai.DocumentProcessorServiceClient(client_options=client_options)


def _send_webhook(webhook_url: Optional[str], status: str, stage: str, data: Dict[Any, Any] = None):
    if not webhook_url:
        return
    payload = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "stage": stage,
        "status": status,
        "data": data or {},
    }
    try:
        response = requests.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=5,
        )
        print(f"✓ Webhook sent: {stage} - {status} (HTTP {response.status_code})")
    except Exception as e:
        print(f"✗ Webhook failed: {str(e)}")


def _bounding_box_from_entity(entity) -> Optional[Dict[str, Any]]:
    """Extract page + polygon from a Document AI entity, if present."""
    if not entity.page_anchor or not entity.page_anchor.page_refs:
        return None

    ref = entity.page_anchor.page_refs[0]
    bbox: Dict[str, Any] = {"page": ref.page}

    if ref.bounding_poly and ref.bounding_poly.normalized_vertices:
        bbox["normalized_vertices"] = [
            {"x": v.x, "y": v.y} for v in ref.bounding_poly.normalized_vertices
        ]
    elif ref.bounding_poly and ref.bounding_poly.vertices:
        bbox["vertices"] = [
            {"x": v.x, "y": v.y} for v in ref.bounding_poly.vertices
        ]
    else:
        return None

    return bbox


def _store_bbox(bounding_boxes: Dict, field_name: str, bbox: Optional[Dict[str, Any]]):
    if not bbox:
        return
    if field_name in bounding_boxes:
        if isinstance(bounding_boxes[field_name], list):
            bounding_boxes[field_name].append(bbox)
        else:
            bounding_boxes[field_name] = [bounding_boxes[field_name], bbox]
    else:
        bounding_boxes[field_name] = bbox


# ---------------------------------------------------------------------------
# Entity parsers
# ---------------------------------------------------------------------------

def _parse_entities(document, document_type=None) -> Dict:
    """Same field-shaping rules as extractor.extract_fields (entities only)."""
    is_cibil = document_type and ("cibil" in document_type.lower() or document_type == "Cibil")
    is_gstr3b = document_type and ("gstr" in document_type.lower() or "GSTR" in document_type)
    is_financial = document_type and "financial" in document_type.lower()
    is_itr6 = document_type and "itr" in document_type.lower()
    is_application_form = document_type and "application" in document_type.lower()

    extracted_data = {}
    for entity in document.entities:
        field_name = entity.type_
        field_value = entity.mention_text

        if entity.properties:
            if is_gstr3b or is_financial or is_itr6:
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                if (is_financial or is_itr6) and field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            elif is_cibil or is_application_form:
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            else:
                nested_data = {}
                for prop in entity.properties:
                    nested_data[prop.type_] = prop.mention_text
                extracted_data[field_name] = nested_data
        else:
            if is_cibil or is_application_form:
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(field_value)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], field_value]
                else:
                    extracted_data[field_name] = field_value
            else:
                extracted_data[field_name] = field_value

    return extracted_data


def _parse_entities_with_bboxes(document, document_type=None):
    """Like _parse_entities, plus per-field bounding boxes from Document AI."""
    is_cibil = document_type and ("cibil" in document_type.lower() or document_type == "Cibil")
    is_gstr3b = document_type and ("gstr" in document_type.lower() or "GSTR" in document_type)
    is_financial = document_type and "financial" in document_type.lower()
    is_itr6 = document_type and "itr" in document_type.lower()
    is_application_form = document_type and "application" in document_type.lower()

    extracted_data = {}
    bounding_boxes = {}

    for entity in document.entities:
        field_name = entity.type_
        field_value = entity.mention_text
        entity_bbox = _bounding_box_from_entity(entity)

        if entity.properties:
            if is_gstr3b or is_financial or is_itr6:
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                if (is_financial or is_itr6) and field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            elif is_cibil or is_application_form:
                nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(nested_data)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], nested_data]
                else:
                    extracted_data[field_name] = nested_data
            else:
                nested_data = {}
                for prop in entity.properties:
                    nested_data[prop.type_] = prop.mention_text
                    _store_bbox(bounding_boxes, prop.type_, _bounding_box_from_entity(prop))
                extracted_data[field_name] = nested_data
        else:
            if is_cibil or is_application_form:
                if field_name in extracted_data:
                    if isinstance(extracted_data[field_name], list):
                        extracted_data[field_name].append(field_value)
                    else:
                        extracted_data[field_name] = [extracted_data[field_name], field_value]
                else:
                    extracted_data[field_name] = field_value
            else:
                extracted_data[field_name] = field_value

        _store_bbox(bounding_boxes, field_name, entity_bbox)

    return extracted_data, bounding_boxes


# ---------------------------------------------------------------------------
# Document AI call helpers
# ---------------------------------------------------------------------------

def _process_gcs(processor_name: str, gcs_uri: str, mime_type: str, process_options=None):
    client = _client()
    request = documentai.ProcessRequest(
        name=processor_name,
        gcs_document=documentai.GcsDocument(gcs_uri=gcs_uri, mime_type=mime_type),
    )
    if process_options:
        request.process_options = process_options
    return client.process_document(request=request).document


# ---------------------------------------------------------------------------
# GCS-based pipeline functions
# ---------------------------------------------------------------------------

def classify_from_gcs_with_webhooks(gcs_uri: str, mime_type: str, webhook_url: Optional[str] = None):
    """Classification-only using Document AI gcsDocument + webhooks."""
    print(f"\n{'='*60}")
    print(f"Classify-only (GCS): {gcs_uri}")
    if webhook_url:
        print(f"Webhook: {webhook_url}")
    print(f"{'='*60}")

    _send_webhook(webhook_url, "in_progress", "classification", {"file": gcs_uri})

    try:
        processor_name = (
            f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}/"
            f"processors/{config.CLASSIFIER_PROCESSOR_ID}/processorVersions/stable"
        )
        document = _process_gcs(processor_name, gcs_uri, mime_type)
        document_type = document.entities[0].type_ if document.entities else None

        if not document_type:
            _send_webhook(webhook_url, "failed", "classification", {
                "file": gcs_uri,
                "error": "Classification returned no result",
            })
            return {
                "file": gcs_uri,
                "status": "error",
                "stage": "classification",
                "message": "Classification failed",
            }

        print(f"Classified as: {document_type}")
        _send_webhook(webhook_url, "completed", "classification", {
            "file": gcs_uri,
            "document_type": document_type,
        })
        return {
            "file": gcs_uri,
            "status": "success",
            "document_type": document_type,
        }

    except Exception as e:
        _send_webhook(webhook_url, "failed", "classification", {
            "file": gcs_uri,
            "error": str(e),
        })
        return {
            "file": gcs_uri,
            "status": "error",
            "stage": "classification",
            "message": f"Classification error: {str(e)}",
        }


def _split_financial_gcs(gcs_uri: str, mime_type: str) -> Dict:
    client = _client()
    processor_name = client.processor_path(
        config.PROJECT_ID, config.LOCATION, config.FINANCIAL_STATEMENT_SPLITTER_ID
    )
    document = _process_gcs(processor_name, gcs_uri, mime_type)
    sections = {}
    for entity in document.entities:
        if entity.page_anchor and entity.page_anchor.page_refs:
            page_refs = entity.page_anchor.page_refs
            start_page = page_refs[0].page
            end_page = page_refs[-1].page if len(page_refs) > 1 else start_page
            sections[entity.type_] = {
                "start_page": start_page,
                "end_page": end_page,
                "page_count": end_page - start_page + 1,
            }
            print(f"  Found {entity.type_}: pages {start_page + 1}-{end_page + 1}")
    return sections


def _extract_fields_gcs(processor_id: str, gcs_uri: str, mime_type: str, document_type=None,
                        start_page=None, end_page=None) -> Dict:
    client = _client()
    processor_name = client.processor_path(config.PROJECT_ID, config.LOCATION, processor_id)
    process_options = None
    if start_page is not None and end_page is not None:
        page_numbers = list(range(start_page + 1, end_page + 2))
        process_options = documentai.ProcessOptions(
            individual_page_selector=documentai.ProcessOptions.IndividualPageSelector(
                pages=page_numbers
            )
        )
        print(f"  → Processing pages {start_page + 1}-{end_page + 1}")

    document = _process_gcs(processor_name, gcs_uri, mime_type, process_options=process_options)
    extracted = _parse_entities(document, document_type)
    print(f"Extracted {len(extracted)} fields")
    return extracted


def _extract_fields_gcs_with_bboxes(processor_id: str, gcs_uri: str, mime_type: str,
                                    document_type=None, start_page=None, end_page=None):
    client = _client()
    processor_name = client.processor_path(config.PROJECT_ID, config.LOCATION, processor_id)
    process_options = None
    if start_page is not None and end_page is not None:
        page_numbers = list(range(start_page + 1, end_page + 2))
        process_options = documentai.ProcessOptions(
            individual_page_selector=documentai.ProcessOptions.IndividualPageSelector(
                pages=page_numbers
            )
        )
        print(f"  → Processing pages {start_page + 1}-{end_page + 1}")

    document = _process_gcs(processor_name, gcs_uri, mime_type, process_options=process_options)
    extracted, bounding_boxes = _parse_entities_with_bboxes(document, document_type)
    print(f"Extracted {len(extracted)} fields ({len(bounding_boxes)} with bounding boxes)")
    return extracted, bounding_boxes


def _extract_financial_gcs(gcs_uri: str, mime_type: str) -> Dict:
    print("\n[Financial Statement - Split & Extract via GCS]")
    sections = _split_financial_gcs(gcs_uri, mime_type)
    if not sections:
        return {"status": "error", "message": "No sections found in financial statement"}

    section_processors = {
        "balance_sheet": config.BALANCE_SHEET_EXTRACTOR_ID,
        "cash_flow_statement": config.CASH_FLOW_EXTRACTOR_ID,
        "Consolidated_statement_of_profit_and_loss": config.PROFIT_LOSS_EXTRACTOR_ID,
        "itr6": config.ITR6_EXTRACTOR_ID,
        "ITR6": config.ITR6_EXTRACTOR_ID,
        "ITR-6": config.ITR6_EXTRACTOR_ID,
    }

    results = {}
    for section_name, section_info in sections.items():
        if section_name.lower() == "notes":
            results[section_name] = {
                "pages": f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}",
                "extracted": False,
                "note": "Notes section not extracted",
            }
            continue

        processor_id = section_processors.get(section_name)
        pages = f"{section_info['start_page'] + 1}-{section_info['end_page'] + 1}"
        if not processor_id:
            results[section_name] = {
                "pages": pages,
                "status": "error",
                "message": "No processor configured for this section",
            }
            continue

        try:
            extracted_data = _extract_fields_gcs(
                processor_id, gcs_uri, mime_type,
                document_type="financial_statement",
                start_page=section_info["start_page"],
                end_page=section_info["end_page"],
            )
            results[section_name] = {"pages": pages, "extracted_fields": extracted_data}
        except Exception as e:
            results[section_name] = {"pages": pages, "status": "error", "message": str(e)}

    return results


def extract_from_gcs_with_webhooks(gcs_uri: str, mime_type: str, document_type: str,
                                   webhook_url: Optional[str] = None):
    """Extraction-only using Document AI gcsDocument + webhooks."""
    print(f"\n{'='*60}")
    print(f"Extract-only (GCS): {gcs_uri}")
    print(f"Document type: {document_type}")
    if webhook_url:
        print(f"Webhook: {webhook_url}")
    print(f"{'='*60}")

    if "financial" in document_type.lower():
        _send_webhook(webhook_url, "in_progress", "extraction", {
            "file": gcs_uri,
            "document_type": document_type,
            "processing_type": "financial_statement_split",
        })
        try:
            sections = _extract_financial_gcs(gcs_uri, mime_type)
            result = {
                "file": gcs_uri,
                "status": "success",
                "document_type": document_type,
                "processing_type": "financial_statement_split",
                "sections": sections,
            }
            _send_webhook(webhook_url, "completed", "extraction", result)
            return result
        except Exception as e:
            _send_webhook(webhook_url, "failed", "extraction", {
                "file": gcs_uri,
                "document_type": document_type,
                "error": str(e),
            })
            return {
                "file": gcs_uri,
                "status": "error",
                "stage": "extraction",
                "document_type": document_type,
                "message": f"Financial statement extraction error: {str(e)}",
            }

    processor_id = route_to_extractor(document_type)
    if not processor_id:
        _send_webhook(webhook_url, "failed", "extraction", {
            "file": gcs_uri,
            "document_type": document_type,
            "error": "No processor found for document type",
        })
        return {
            "file": gcs_uri,
            "status": "error",
            "stage": "routing",
            "document_type": document_type,
            "message": "No processor found for document type",
        }

    _send_webhook(webhook_url, "in_progress", "extraction", {
        "file": gcs_uri,
        "document_type": document_type,
        "processor_id": processor_id,
    })

    try:
        extracted_fields = _extract_fields_gcs(
            processor_id, gcs_uri, mime_type, document_type=document_type
        )
        result = {
            "file": gcs_uri,
            "status": "success",
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_fields,
        }
        _send_webhook(webhook_url, "completed", "extraction", result)
        return result
    except Exception as e:
        _send_webhook(webhook_url, "failed", "extraction", {
            "file": gcs_uri,
            "document_type": document_type,
            "processor_id": processor_id,
            "error": str(e),
        })
        return {
            "file": gcs_uri,
            "status": "error",
            "stage": "extraction",
            "document_type": document_type,
            "processor_id": processor_id,
            "message": f"Extraction error: {str(e)}",
        }


def extract_from_gcs_with_webhooks_bboxes(gcs_uri: str, mime_type: str, document_type: str,
                                          webhook_url: Optional[str] = None):
    """Extraction-only via gcsDocument + webhooks, with per-field bounding boxes."""
    print(f"\n{'='*60}")
    print(f"Extract-only with bboxes (GCS): {gcs_uri}")
    print(f"Document type: {document_type}")
    if webhook_url:
        print(f"Webhook: {webhook_url}")
    print(f"{'='*60}")

    if "financial" in document_type.lower():
        return extract_from_gcs_with_webhooks(
            gcs_uri=gcs_uri, mime_type=mime_type,
            document_type=document_type, webhook_url=webhook_url,
        )

    processor_id = route_to_extractor(document_type)
    if not processor_id:
        _send_webhook(webhook_url, "failed", "extraction", {
            "file": gcs_uri,
            "document_type": document_type,
            "error": "No processor found for document type",
        })
        return {
            "file": gcs_uri,
            "status": "error",
            "stage": "routing",
            "document_type": document_type,
            "message": "No processor found for document type",
        }

    _send_webhook(webhook_url, "in_progress", "extraction", {
        "file": gcs_uri,
        "document_type": document_type,
        "processor_id": processor_id,
    })

    try:
        extracted_fields, bounding_boxes = _extract_fields_gcs_with_bboxes(
            processor_id, gcs_uri, mime_type, document_type=document_type
        )
        result = {
            "file": gcs_uri,
            "status": "success",
            "document_type": document_type,
            "processor_id": processor_id,
            "extracted_fields": extracted_fields,
            "bounding_boxes": bounding_boxes,
        }
        _send_webhook(webhook_url, "completed", "extraction", result)
        return result
    except Exception as e:
        _send_webhook(webhook_url, "failed", "extraction", {
            "file": gcs_uri,
            "document_type": document_type,
            "processor_id": processor_id,
            "error": str(e),
        })
        return {
            "file": gcs_uri,
            "status": "error",
            "stage": "extraction",
            "document_type": document_type,
            "processor_id": processor_id,
            "message": f"Extraction error: {str(e)}",
        }
