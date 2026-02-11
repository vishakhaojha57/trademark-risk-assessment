import os
import sys
import uuid
import re
from typing import List, Dict, Any, Optional

# Third-party imports
try:
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: Missing dependencies. Please run 'pip install -r requirements.txt'", file=sys.stderr)
    sys.exit(1)

# Configure paths relative to this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, "..")
CHROMA_DB_PATH = os.path.join(DATA_DIR, "chroma_db")

class TmepRetriever:
    """
    Manages ingestion and retrieval of TMEP content using vector embeddings.
    """

    def __init__(self, persist_directory: str = CHROMA_DB_PATH, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initializes the retriever with a ChromaDB client and an embedding model.
        
        Args:
            persist_directory (str): Path to store the vector database.
            model_name (str): SentenceTransformer model to use for embeddings.
        """
        self.persist_directory = persist_directory
        self.model_name = model_name
        
        # Initialize Embedding Model
        try:
            self.model = SentenceTransformer(model_name)
        except Exception as e:
            print(f"Error loading embedding model '{model_name}': {e}", file=sys.stderr)
            sys.exit(1)

        # Initialize ChromaDB Client
        # Using PersistentClient to save data between runs
        try:
            self.client = chromadb.PersistentClient(path=persist_directory)
            self.collection = self.client.get_or_create_collection(name="tmep_vectors")
        except Exception as e:
            print(f"Error initializing ChromaDB client: {e}", file=sys.stderr)
            sys.exit(1)

    def _chunk_text(self, text: str, chunk_size_tokens: int = 500, overlap_tokens: int = 50) -> List[str]:
        """
        Splits text into chunks of approximately chunk_size_tokens.
        
        Approximation: 1 token ~= 4 characters.
        chunk_size_chars ~= 500 * 4 = 2000
        overlap_chars ~= 50 * 4 = 200 
        """
        char_limit = chunk_size_tokens * 4
        overlap_chars = overlap_tokens * 4
        
        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = start + char_limit
            
            # Adjust end to not break words if possible
            if end < text_len:
                # Look for last space within the limit
                last_space = text.rfind(' ', start, end)
                if last_space != -1:
                    end = last_space
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            # Move start forward, respecting overlap
            start = end - overlap_chars
            
            # Avoid infinite loop if overlap is too large or chunk too small
            if start >= end:
                start = end

        return chunks

    def ingest_file(self, file_path: str, source_url: str = "") -> int:
        """
        Loads a file (HTML or Text), chunks it, embeds it, and stores in ChromaDB.
        
        Args:
            file_path (str): Path to the content file.
            source_url (str): Source URL for metadata tracking.
            
        Returns:
            int: Number of chunks ingested.
        """
        if not os.path.exists(file_path):
            print(f"File not found: {file_path}", file=sys.stderr)
            return 0

        # Load Content
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()
        except Exception as e:
            print(f"Error reading file {file_path}: {e}", file=sys.stderr)
            return 0

        # Parse Logic (HTML vs Text)
        text_content = raw_content
        title = os.path.basename(file_path)
        
        if file_path.lower().endswith(('.html', '.htm')):
            soup = BeautifulSoup(raw_content, 'html.parser')
            # remove scripts and styles
            for script in soup(["script", "style"]):
                script.extract()
            text_content = soup.get_text(separator=' ', strip=True)
            if soup.title:
                title = soup.title.string

        # Extract Section ID (Simple regex heuristic for TMEP ####.##)
        # This assumes the file represents a section or contains them.
        # Ideally, we'd split by section headers, but for this task we chunk the whole file.
        section_match = re.search(r'TMEP\s*(\d{3,4}(?:\.\d{1,2})?)', text_content, re.IGNORECASE)
        tmep_section_id = section_match.group(1) if section_match else "Unknown"

        chunks = self._chunk_text(text_content)
        
        if not chunks:
            return 0

        # Create Embeddings
        embeddings = self.model.encode(chunks).tolist()
        
        # Prepare Data for Chroma
        ids = [str(uuid.uuid4()) for _ in chunks]
        metadatas = [{
            "tmep_section": tmep_section_id,
            "section_title": title,
            "source_url": source_url,
            "chunk_index": i
        } for i in range(len(chunks))]

        # Add to Collection
        self.collection.add(
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )
        
        print(f"Ingested {len(chunks)} chunks from {file_path}")
        return len(chunks)

    def search_tmep(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Searches the TMEP database for relevant chunks using vector similarity.
        
        Args:
            query (str): The search query.
            top_k (int): Number of results to return.
            
        Returns:
            List[Dict[str, Any]]: List of results with 'content', 'metadata', and 'id'.
        """
        if not query:
            return []

        # Generate query embedding
        query_embedding = self.model.encode([query]).tolist()
        
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k
        )
        
        # Format output
        formatted_results = []
        if results['documents']:
            # results is a dict of lists (batch queries), so we take index 0
            docs = results['documents'][0]
            metas = results['metadatas'][0]
            ids = results['ids'][0]
            
            for i in range(len(docs)):
                formatted_results.append({
                    "id": metas[i].get("tmep_section", "Unknown"), # Mapping ID to section number for compatibility
                    "content": docs[i],
                    "metadata": metas[i],
                    "chunk_id": ids[i]
                })
                
        return formatted_results

    # Compatibility wrapper for existing code (generate_report.py calls search(query, limit))
    def search(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        return self.search_tmep(query, top_k=limit)

def main():
    """
    CLI interface for TMEP Retrieval.
    Usage:
        python retrieve_tmep.py ingest <file_path> [source_url]
        python retrieve_tmep.py search <query>
    """
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python retrieve_tmep.py ingest <file_path> [source_url]")
        print("  python retrieve_tmep.py search <query>")
        sys.exit(1)

    command = sys.argv[1].lower()
    
    retriever = TmepRetriever()

    if command == "ingest":
        if len(sys.argv) < 3:
            print("Usage: python retrieve_tmep.py ingest <file_path>", file=sys.stderr)
            sys.exit(1)
        
        file_path = sys.argv[2]
        source_url = sys.argv[3] if len(sys.argv) > 3 else "local_file"
        retriever.ingest_file(file_path, source_url)

    elif command == "search":
        if len(sys.argv) < 3:
            print("Usage: python retrieve_tmep.py search <query>", file=sys.stderr)
            sys.exit(1)
        
        query = " ".join(sys.argv[2:])
        results = retriever.search_tmep(query)
        
        # Print JSON for easy piping
        import json
        print(json.dumps(results, indent=4))

    else:
        print(f"Unknown command: {command}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
