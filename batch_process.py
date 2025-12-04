import os
import json
from pathlib import Path
from pipeline import process_document


def batch_process(input_folder, output_folder="output"):
    """
    Process all documents in input folder.
    Save JSON results to output folder.
    """
    # Create output folder
    os.makedirs(output_folder, exist_ok=True)
    
    # Get all files
    input_path = Path(input_folder)
    files = list(input_path.glob("*.pdf")) + \
            list(input_path.glob("*.png")) + \
            list(input_path.glob("*.jpg")) + \
            list(input_path.glob("*.jpeg")) + \
            list(input_path.glob("*.tiff"))
    
    if not files:
        print(f"No documents found in {input_folder}")
        return
    
    print(f"Found {len(files)} documents to process")
    
    results = []
    
    for idx, file_path in enumerate(files, 1):
        print(f"\n{'#'*60}")
        print(f"Document {idx}/{len(files)}")
        print(f"{'#'*60}")
        
        try:
            result = process_document(str(file_path))
            results.append(result)
            
            # Save individual result
            output_file = os.path.join(
                output_folder,
                f"{file_path.stem}_result.json"
            )
            with open(output_file, "w") as f:
                json.dump(result, f, indent=2)
            
            print(f"✓ Saved result to: {output_file}")
            
        except Exception as e:
            error_result = {
                "file": str(file_path),
                "status": "error",
                "message": str(e)
            }
            results.append(error_result)
            print(f"✗ Error processing {file_path}: {e}")
    
    # Save summary
    summary_file = os.path.join(output_folder, "batch_summary.json")
    summary = {
        "total_documents": len(files),
        "successful": sum(1 for r in results if r.get("status") == "success"),
        "failed": sum(1 for r in results if r.get("status") == "error"),
        "results": results
    }
    
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2)
    
    print(f"\n{'='*60}")
    print("BATCH PROCESSING COMPLETE")
    print(f"{'='*60}")
    print(f"Total: {summary['total_documents']}")
    print(f"Success: {summary['successful']}")
    print(f"Failed: {summary['failed']}")
    print(f"Summary saved to: {summary_file}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python batch_process.py <input_folder> [output_folder]")
        sys.exit(1)
    
    input_folder = sys.argv[1]
    output_folder = sys.argv[2] if len(sys.argv) > 2 else "output"
    
    batch_process(input_folder, output_folder)
