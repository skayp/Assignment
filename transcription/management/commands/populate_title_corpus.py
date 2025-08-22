# management/commands/populate_title_corpus.py
from django.core.management.base import BaseCommand
import sqlite3
import numpy as np
from sentence_transformers import SentenceTransformer


class Command(BaseCommand):
    help = 'Populate title corpus database'
    
    def handle(self, *args, **options):
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Connect to SQLite database
        conn = sqlite3.connect('data/title_corpus.db')
        cursor = conn.cursor()
        
        # Create table if it doesn't exist
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS title_corpus (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                embedding BLOB
            )
        ''')
        
        # Sample titles (you should replace with your actual 50k titles)
        sample_titles = [
            "How to Build a Successful Blog",
            "The Ultimate Guide to SEO Optimization",
            "10 Tips for Better Content Marketing",
           
        ]
        import random

        topics = ["AI", "Python", "Cloud", "Fitness", "Nutrition", "Startup", "Marketing", "Travel", "Design", "Finance"]
        formats = [
            "Top 10 {topic} Tips",
            "Beginner’s Guide to {topic}",
            "Future of {topic} in 2025",
            "How to Master {topic}",
            "Why {topic} Matters Today",
            "{topic} Mistakes to Avoid",
            "Secrets of Successful {topic}",
            "{topic} Trends You Should Know",
            "Step-by-Step {topic} Tutorial",
            "Advanced {topic} Strategies"
        ]

        # titles = []
        for i in range(300):  # generate 300 titles
            topic = random.choice(topics)
            template = random.choice(formats)
            sample_titles.append(template.format(topic=topic))

        for title in sample_titles:
            embedding = model.encode(title)
            embedding_blob = embedding.tobytes()
            
            cursor.execute(
                'INSERT INTO title_corpus (title, embedding) VALUES (?, ?)',
                (title, embedding_blob)
            )
        
        conn.commit()
        conn.close()
        
        self.stdout.write(
            self.style.SUCCESS('Successfully populated title corpus')
        )