"""
ITR-6 Document Processor V2
Handles large ITR-6 documents by processing them in page ranges
without physically splitting the PDF file.
Uses Document AI's page selection feature to process chunks.
Includes rate limiting to avoid quota errors.
"""
import json
import os
import time
from google.cloud import documentai_v1 as documentai
import config
from extractor import extract_nested_properties


def get_pdf_page_count(file_path):
    """
    Get the number of pages in a PDF without fully parsing it.
    Uses a simple approach that works with most PDFs.
    """
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(file_path)
        return len(reader.pages)
    except:
        # If PyPDF2 fails, return None and we'll process the whole document
        return None


def extract_itr6_page_range(file_content, start_page, end_page, processor_id):
    """
    Extract data from a specific page range of the ITR-6 document.
    
    Args:
        file_content: PDF file content as bytes
        start_page: Starting page number (0-indexed)
        end_page: Ending page number (0-indexed)
        processor_id: Document AI processor ID
    
    Returns:
        Dict of extracted data
    """
    print(f"\n  Processing pages {start_page + 1}-{end_page + 1}...")
    
    # Use EU endpoint if location is eu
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
    
    # Create individual page selector with page numbers (1-indexed)
    page_numbers = list(range(start_page + 1, end_page + 2))  # +1 for 1-indexing, +2 for inclusive end
    process_options = documentai.ProcessOptions(
        individual_page_selector=documentai.ProcessOptions.IndividualPageSelector(
            pages=page_numbers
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
    
    # Process document
    result = client.process_document(request=request)
    document = result.document
    
    # Extract entities with 3-level nesting (ITR-6 uses nested structure)
    extracted_data = {}
    
    for entity in document.entities:
        field_name = entity.type_
        
        if entity.properties:
            # Handle 3-level nested structure
            nested_data = extract_nested_properties(entity, depth=0, max_depth=3)
            
            # Handle duplicate line items (store as list)
            if field_name in extracted_data:
                if isinstance(extracted_data[field_name], list):
                    extracted_data[field_name].append(nested_data)
                else:
                    extracted_data[field_name] = [extracted_data[field_name], nested_data]
            else:
                extracted_data[field_name] = nested_data
        else:
            # Simple field
            field_value = entity.mention_text
            if field_name in extracted_data:
                if isinstance(extracted_data[field_name], list):
                    extracted_data[field_name].append(field_value)
                else:
                    extracted_data[field_name] = [extracted_data[field_name], field_value]
            else:
                extracted_data[field_name] = field_value
    
    print(f"  ✓ Extracted {len(extracted_data)} fields from pages {start_page + 1}-{end_page + 1}")
    return extracted_data


def merge_extracted_data(chunk_results):
    """
    Merge extracted data from multiple chunks into a single result.
    Handles duplicate fields by combining them into lists.
    
    Args:
        chunk_results: List of dicts containing extracted data from each chunk
    
    Returns:
        Merged dict with all extracted data
    """
    print("\nMerging results from all chunks...")
    merged_data = {}
    
    for chunk_data in chunk_results:
        for field_name, field_value in chunk_data.items():
            if field_name in merged_data:
                # Field already exists, merge values
                existing = merged_data[field_name]
                
                # Convert to list if not already
                if not isinstance(existing, list):
                    existing = [existing]
                
                # Add new value(s)
                if isinstance(field_value, list):
                    existing.extend(field_value)
                else:
                    existing.append(field_value)
                
                merged_data[field_name] = existing
            else:
                # New field
                merged_data[field_name] = field_value
    
    print(f"✓ Merged data contains {len(merged_data)} unique fields")
    return merged_data


def process_itr6_document(file_path, output_path=None, max_pages_per_chunk=30, delay_between_chunks=65):
    """
    Process a large ITR-6 document by processing it in page ranges.
    
    Args:
        file_path: Path to the ITR-6 PDF file
        output_path: Optional path to save the JSON output (default: auto-generated)
        max_pages_per_chunk: Maximum pages per chunk (default: 30)
        delay_between_chunks: Seconds to wait between chunks to avoid quota limits (default: 65)
    
    Returns:
        Dict with processing results
    """
    print("="*60)
    print("ITR-6 Document Processor V2")
    print("="*60)
    print(f"Input file: {file_path}")
    print(f"Rate limiting: {delay_between_chunks}s delay between chunks")
    
    # Check if ITR6_EXTRACTOR_ID is configured
    if not config.ITR6_EXTRACTOR_ID:
        return {
            "status": "error",
            "message": "ITR6_EXTRACTOR_ID not configured in .env file"
        }
    
    try:
        # Step 1: Read the PDF file
        print("\n[1/3] Reading PDF file...")
        with open(file_path, "rb") as f:
            file_content = f.read()
        
        # Try to get page count
        total_pages = get_pdf_page_count(file_path)
        
        if total_pages is None:
            print("  Warning: Could not determine page count, processing entire document...")
            # Process entire document without page ranges
            print("\n[2/3] Processing entire document...")
            extracted_data = extract_itr6_page_range(
                file_content,
                0,
                999,  # Large number to include all pages
                config.ITR6_EXTRACTOR_ID
            )
            
            result = {
                "file": file_path,
                "status": "success",
                "document_type": "ITR-6",
                "processing_info": {
                    "total_pages": "unknown",
                    "chunks_processed": 1,
                    "note": "Processed entire document (page count unavailable)"
                },
                "extracted_fields": extracted_data
            }
        else:
            print(f"  Total pages: {total_pages}")
            
            # Step 2: Process in chunks
            print(f"\n[2/3] Processing in chunks of {max_pages_per_chunk} pages...")
            chunk_results = []
            chunks_info = []
            
            for start_page in range(0, total_pages, max_pages_per_chunk):
                end_page = min(start_page + max_pages_per_chunk - 1, total_pages - 1)
                chunk_num = len(chunks_info) + 1
                
                print(f"\nChunk {chunk_num}:")
                try:
                    chunk_data = extract_itr6_page_range(
                        file_content,
                        start_page,
                        end_page,
                        config.ITR6_EXTRACTOR_ID
                    )
                    chunk_results.append(chunk_data)
                    chunks_info.append({
                        "chunk": chunk_num,
                        "pages": f"{start_page + 1}-{end_page + 1}",
                        "status": "success"
                    })
                    
                    # Add delay between chunks to avoid quota limits (except after last chunk)
                    if end_page < total_pages - 1:
                        print(f"  ⏳ Waiting {delay_between_chunks}s before next chunk (quota management)...")
                        time.sleep(delay_between_chunks)
                        
                except Exception as e:
                    error_msg = str(e)
                    print(f"  ✗ Error processing chunk {chunk_num}: {error_msg}")
                    
                    # Check if it's a quota error
                    if "429" in error_msg or "Quota exceeded" in error_msg:
                        print(f"  ⚠️  Quota limit hit. Waiting 120s before retry...")
                        time.sleep(120)
                        
                        # Retry once
                        try:
                            print(f"  🔄 Retrying chunk {chunk_num}...")
                            chunk_data = extract_itr6_page_range(
                                file_content,
                                start_page,
                                end_page,
                                config.ITR6_EXTRACTOR_ID
                            )
                            chunk_results.append(chunk_data)
                            chunks_info.append({
                                "chunk": chunk_num,
                                "pages": f"{start_page + 1}-{end_page + 1}",
                                "status": "success (retried)"
                            })
                            
                            # Add delay after retry
                            if end_page < total_pages - 1:
                                print(f"  ⏳ Waiting {delay_between_chunks}s before next chunk...")
                                time.sleep(delay_between_chunks)
                        except Exception as retry_error:
                            print(f"  ✗ Retry failed: {str(retry_error)}")
                            chunk_results.append({
                                "_error": f"Chunk {chunk_num} failed: {str(retry_error)}",
                                "_pages": f"{start_page + 1}-{end_page + 1}"
                            })
                            chunks_info.append({
                                "chunk": chunk_num,
                                "pages": f"{start_page + 1}-{end_page + 1}",
                                "status": "error",
                                "error": str(retry_error)
                            })
                    else:
                        chunk_results.append({
                            "_error": f"Chunk {chunk_num} failed: {error_msg}",
                            "_pages": f"{start_page + 1}-{end_page + 1}"
                        })
                        chunks_info.append({
                            "chunk": chunk_num,
                            "pages": f"{start_page + 1}-{end_page + 1}",
                            "status": "error",
                            "error": error_msg
                        })
            
            # Step 3: Merge results
            print(f"\n[3/3] Merging results...")
            merged_data = merge_extracted_data(chunk_results)
            
            # Build final result
            result = {
                "file": file_path,
                "status": "success",
                "document_type": "ITR-6",
                "processing_info": {
                    "total_pages": total_pages,
                    "chunks_processed": len(chunks_info),
                    "max_pages_per_chunk": max_pages_per_chunk,
                    "chunks": chunks_info
                },
                "extracted_fields": merged_data
            }
        
        # Save to output file
        if output_path is None:
            output_path = file_path.replace('.pdf', '_itr6_result.json')
        
        # Create output directory if it doesn't exist
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Processing completed successfully")
        print(f"✓ Output saved to: {output_path}")
        
        return result
        
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "file": file_path,
            "status": "error",
            "message": str(e)
        }


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python itr6_processor_v2.py <file_path> [output_path] [max_pages_per_chunk] [delay_seconds]")
        print("\nExample:")
        print("  python itr6_processor_v2.py input_documents/itr6.pdf")
        print("  python itr6_processor_v2.py input_documents/itr6.pdf output/result.json 25 70")
        print("\nNote: delay_seconds is the wait time between chunks (default: 65s)")
        sys.exit(1)
    
    file_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    max_pages = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    delay = int(sys.argv[4]) if len(sys.argv) > 4 else 65
    
    result = process_itr6_document(file_path, output_path, max_pages, delay)
    
    print("\n" + "="*60)
    print("SUMMARY:")
    print("="*60)
    print(f"Status: {result['status']}")
    if result['status'] == 'success':
        print(f"Total fields extracted: {len(result['extracted_fields'])}")
        if isinstance(result['processing_info'].get('chunks_processed'), int):
            print(f"Chunks processed: {result['processing_info']['chunks_processed']}")
    else:
        print(f"Error: {result.get('message', 'Unknown error')}")
