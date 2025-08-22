import sqlite3
import json
import re
from typing import List, Dict, Any
import openai
from sentence_transformers import SentenceTransformer
import numpy as np
import os
from django.conf import settings

class BlogSuggestionService:
    def __init__(self):
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self.openai_client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
        
        # Path to your SQLite corpus
        self.corpus_db_path = os.path.join(settings.BASE_DIR, 'data', 'title_corpus.db')
        
    def _get_closest_titles(self, embedding: np.ndarray, top_k: int = 10) -> List[str]:
        """Find closest title matches in the corpus"""
        conn = sqlite3.connect(self.corpus_db_path)
        cursor = conn.cursor()
        
        # Get all embeddings and titles
        cursor.execute("SELECT embedding, title FROM title_corpus")
        results = cursor.fetchall()
        
        # Calculate similarities
        similarities = []
        for db_embedding, title in results:
            db_embedding_array = np.frombuffer(db_embedding, dtype=np.float32)
            similarity = np.dot(embedding, db_embedding_array) / (
                np.linalg.norm(embedding) * np.linalg.norm(db_embedding_array)
            )
            similarities.append((similarity, title))
        
        # Sort by similarity and return top matches
        similarities.sort(key=lambda x: x[0], reverse=True)
        print([title for _, title in similarities[:top_k]])
        return [title for _, title in similarities[:top_k]]
    
    def _clean_title(self, title: str) -> str:
        """Remove common stop words from beginning of title"""
        stop_words = {'the', 'a', 'an', 'how', 'why', 'what', 'when', 'where', 'which', 'who'}
        words = title.split()
        
        if words and words[0].lower() in stop_words:
            words = words[1:]
        
        return ' '.join(words).strip()
    
    def _generate_slug(self, title: str) -> str:
        """Generate kebab-case slug with max 8 tokens"""
        # Clean and convert to kebab case
        slug = re.sub(r'[^\w\s-]', '', title.lower())
        slug = re.sub(r'[\s_-]+', '-', slug)
        slug = slug.strip('-')
        
        # Limit to 8 tokens
        tokens = slug.split('-')
        return '-'.join(tokens[:8])
    
    def _call_openai(self, body_markdown: str, candidate_titles: List[str]) -> Dict[str, Any]:
        """Call OpenAI API to generate suggestions"""
        prompt = f"""
        Based on the following blog post content and some candidate titles, generate:
        
        1. Three high-quality, engaging title suggestions (each under 60 characters)
        2. An SEO meta description (around 155 characters)
        3. Five relevant keyword suggestions
        4. A kebab-case slug (max 8 words)
        
        Blog Content:
        {body_markdown[:2000]}  # Limit context length
        
        Candidate Titles for inspiration:
        {', '.join(candidate_titles[:5])}
        
        Return ONLY valid JSON in this exact format:
        {{
            "titles": ["title1", "title2", "title3"],
            "meta_description": "description text",
            "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],
            "slug": "kebab-case-slug"
        }}
        """
        
        response = self.openai_client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "You are an expert SEO content strategist and copywriter."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )
        
        return json.loads(response.choices[0].message.content)
    
    def generate_suggestions(self, body_markdown: str) -> Dict[str, Any]:
        """Main method to generate all suggestions"""
        # Generate embedding for the blog post
        embedding = self.model.encode(body_markdown)
        
        # Find closest title matches
        candidate_titles = self._get_closest_titles(embedding)
        
        # Get AI-generated suggestions
        suggestions = self._call_openai(body_markdown, candidate_titles)
        
        # Apply heuristics
        cleaned_titles = []
        for title in suggestions['titles']:
            cleaned_title = self._clean_title(title)
            if len(cleaned_title) <= 60 and cleaned_title:
                cleaned_titles.append(cleaned_title)
        
        # Ensure we have exactly 3 titles
        if len(cleaned_titles) < 3:
            # Fallback: use some candidate titles
            for candidate in candidate_titles:
                if len(candidate) <= 60 and candidate not in cleaned_titles:
                    cleaned_titles.append(candidate)
                    if len(cleaned_titles) >= 3:
                        break
        
        suggestions['titles'] = cleaned_titles[:3]
        
        # Generate slug if not provided or invalid
        if 'slug' not in suggestions or not suggestions['slug']:
            best_title = cleaned_titles[0] if cleaned_titles else candidate_titles[0]
            suggestions['slug'] = self._generate_slug(best_title)
        
        return suggestions