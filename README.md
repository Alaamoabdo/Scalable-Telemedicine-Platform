# Scalable Telemedicine Platform

A dockerized telemedicine platform: video service, backend API, database, web dashboard, Nginx, and monitoring.

## What is inside
- Backend API and PostgreSQL database
- Web dashboard (frontend) and video service
- Nginx reverse proxy
- Prometheus and Grafana monitoring
- Kubernetes manifests (k8s folder)
- CI with GitHub Actions (.github/workflows/ci.yml)
- Ansible playbook for server setup (ansible folder)

## Run locally
1. Copy the env file: copy .env.example .env
2. Start everything: docker compose up -d --build
3. Check the backend: open localhost:5000/health
4. Open the dashboard through Nginx: localhost

Stop with: docker compose down

## CI (GitHub Actions)
On every push, the workflow builds the Docker images, starts the services, and tests the backend health endpoint.

## Deployment with Ansible
Put the server IP in ansible/inventory.ini, then run:
ansible-playbook -i ansible/inventory.ini ansible/playbook.yml

## Team
Built by the project team for DEPI.
