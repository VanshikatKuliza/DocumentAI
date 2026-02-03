"""
ITR-6 Document Processor
Handles large ITR-6 documents by splitting them into chunks (max 30 pages per chunk)
and merging the extracted results into a single JSON output.
"""
import json
import tempfile
import os
from PyPDF2 import PdfReader, PdfWriter
from google.cloud import documentai_v1 as documentai
import config
from extractor import extract_nested_properties


def split_pdf_into_chunks(file_path, max_pages=30):
    """
    Split a PDF into chunks of max_pages.
    
    Args:
        file_path: Path to the PDF file
        max_pages: Maximum pages per chunk (default: 30)
    
    Returns:
        List of tuples: [(chunk_file_path, start_page, end_page), ...]
    """
    try:
        reader = PdfReader(file_path)
        total_pages = len(reader.pages)
        
        print(f"Total pages in document: {total_pages}")
        print(f"Splitting into chunks of {max_pages} pages...")
        
        chunks = []
        temp_files = []
        
        for start_page in range(0, total_pages, max_pages):
            end_page = min(start_page + max_pages - 1, total_pages - 1)
            
            print(f"  Creating chunk for pages {start_page + 1}-{end_page + 1}...")
            
            # Create a new PDF with the chunk
            writer = PdfWriter()
            for page_num in range(start_page, end_page + 1):
                writer.add_page(reader.pages[page_num])
            
            # Save to temporary file with proper binary mode
            temp_path = tempfile.mktemp(suffix='.pdf')
            print(f"  Writing to: {temp_path}")
            
            try:
                with open(temp_path, 'wb') as temp_file:
                    writer.write(temp_file)
                print(f"  ✓ Chunk {len(chunks) + 1}: pages {start_page + 1}-{end_page + 1}")
            except Exception as write_error:
                print(f"  ✗ Error writing chunk: {write_error}")
                raise
            
            chunks.append((temp_path, start_page, end_page))
            temp_files.append(temp_path)
        
        return chunks, temp_files
    
    except Exception as e:
        print(f"Error in split_pdf_into_chunks: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise


def extract_itr6_chunk(chunk_path, start_page, end_page, processor_id):
    """
    Extract data from a single ITR-6 chunk.
    
    Args:
        chunk_path: Path to the chunk PDF
        start_page: Starting page number (0-indexed, for reference)
        end_page: Ending page number (0-indexed, for reference)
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
    
    # Read chunk file
    with open(chunk_path, "rb") as f:
        file_content = f.read()
    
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
            mime_type="application/pdf"
        )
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
    
    print(f"  ✓ Extracted {len(extracted_data)} fields from chunk")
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


def process_itr6_document(file_path, output_path=None, max_pages_per_chunk=30):
    """
    Process a large ITR-6 document by splitting it into chunks and merging results.
    
    Args:
        file_path: Path to the ITR-6 PDF file
        output_path: Optional path to save the JSON output (default: auto-generated)
        max_pages_per_chunk: Maximum pages per chunk (default: 30)
    
    Returns:
        Dict with processing results
    """
    print("="*60)
    print("ITR-6 Document Processor")
    print("="*60)
    print(f"Input file: {file_path}")
    
    # Check if ITR6_EXTRACTOR_ID is configured
    if not config.ITR6_EXTRACTOR_ID:
        return {
            "status": "error",
            "message": "ITR6_EXTRACTOR_ID not configured in .env file"
        }
    
    try:
        # Step 1: Split PDF into chunks
        print("\n[1/3] Splitting PDF into chunks...")
        chunks, temp_files = split_pdf_into_chunks(file_path, max_pages_per_chunk)
        
        # Step 2: Extract data from each chunk
        print(f"\n[2/3] Extracting data from {len(chunks)} chunks...")
        chunk_results = []
        
        for i, (chunk_path, start_page, end_page) in enumerate(chunks, 1):
            print(f"\nChunk {i}/{len(chunks)}:")
            try:
                chunk_data = extract_itr6_chunk(
                    chunk_path,
                    start_page,
                    end_page,
                    config.ITR6_EXTRACTOR_ID
                )
                chunk_results.append(chunk_data)
            except Exception as e:
                print(f"  ✗ Error processing chunk {i}: {str(e)}")
                chunk_results.append({
                    "_error": f"Chunk {i} failed: {str(e)}",
                    "_pages": f"{start_page + 1}-{end_page + 1}"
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
                "total_pages": sum(end - start + 1 for _, start, end in chunks),
                "chunks_processed": len(chunks),
                "max_pages_per_chunk": max_pages_per_chunk
            },
            "extracted_fields": merged_data
        }
        
        # Save to output file
        if output_path is None:
            output_path = file_path.replace('.pdf', '_itr6_result.json')
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Processing completed successfully")
        print(f"✓ Output saved to: {output_path}")
        
        # Clean up temporary files
        for temp_file in temp_files:
            try:
                os.unlink(temp_file)
            except:
                pass
        
        return result
        
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        return {
            "file": file_path,
            "status": "error",
            "message": str(e)
        }


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python itr6_processor.py <file_path> [output_path] [max_pages_per_chunk]")
        print("\nExample:")
        print("  python itr6_processor.py input_documents/itr6.pdf")
        print("  python itr6_processor.py input_documents/itr6.pdf output/result.json 25")
        sys.exit(1)
    
    file_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    max_pages = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    
    result = process_itr6_document(file_path, output_path, max_pages)
    
    print("\n" + "="*60)
    print("SUMMARY:")
    print("="*60)
    print(f"Status: {result['status']}")
    if result['status'] == 'success':
        print(f"Total fields extracted: {len(result['extracted_fields'])}")
        print(f"Chunks processed: {result['processing_info']['chunks_processed']}")
    else:
        print(f"Error: {result.get('message', 'Unknown error')}")
