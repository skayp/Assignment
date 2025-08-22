# Makefile for developer convenience
PROJECT_NAME=transcriber
COMPOSE=docker compose -f docker-compose.yml

.PHONY: help dev-up dev-down logs ingest-sample e2e test lint

help:
	@echo "Available commands:"
	@echo "  make dev-up        → Spin up app stack (Django, Redis, Postgres, MinIO)"
	@echo "  make dev-down      → Tear down app stack"
	@echo "  make logs          → Show logs from all services"
	@echo "  make ingest-sample → Fetch sample audio + blog post, push through pipeline"
	@echo "  make e2e           → Run end-to-end user flow tests"
	@echo "  make test          → Run unit tests with coverage"


dev-up:
	sudo $(COMPOSE) up -d --build

dev-down:
	sudo $(COMPOSE) down -v

logs:
	sudo $(COMPOSE) logs -f

ingest-sample:
	
	@echo "Uploading audio file..."
	@TASK_ID=$$(curl -s -X POST "http://localhost:8007/api/v1/transcribe/" \
		-F "file=@./test.wav" | jq -r '.task_id'); \
	echo "Task ID: $$TASK_ID"; \
	echo "Listening for SSE events..."; \
	curl -N "http://localhost:8007/api/v1/transcribe/$$TASK_ID/stream/"

	
	curl -X POST "http://localhost:8007/api/v1/transcribe/blog/suggest/" \
		-H "Content-Type: application/json" \
		-d '{"body_markdown": "# The Future of Artificial Intelligence\\n\\nArtificial Intelligence is transforming industries at an unprecedented pace. From healthcare to finance, AI algorithms are enabling breakthroughs that were once thought impossible. Machine learning models can now diagnose diseases with higher accuracy than human doctors, while natural language processing systems can generate human-like text and engage in meaningful conversations.\\n\\n## Key AI Technologies\\n\\n**Machine Learning**: Supervised, unsupervised, and reinforcement learning techniques are driving innovation across sectors. Deep learning architectures like transformers have revolutionized natural language processing.\\n\\n**Computer Vision**: AI systems can now interpret and understand visual information, enabling applications in autonomous vehicles, medical imaging, and security systems.\\n\\n**Natural Language Processing**: Modern LLMs like GPT-4 can understand context, generate creative content, and assist with complex problem-solving tasks.\\n\\n## Ethical Considerations\\n\\nAs AI becomes more powerful, we must address ethical concerns around bias, privacy, and job displacement. Responsible AI development requires transparent algorithms and robust governance frameworks.\\n\\n## The Road Ahead\\n\\nThe future of AI holds incredible potential. With advancements in quantum computing and neuromorphic chips, we may see AI systems that surpass human intelligence in specific domains while working collaboratively with humans to solve global challenges."}'

e2e:
	pytest tests/e2e --disable-warnings -q

test:
	pytest --cov=transcription --cov-report=term-missing

