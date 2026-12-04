# MediScale - QA Test Plan & Monitoring Overview
**Prepared by:** Basel Mohamed Taher Abou Abdo (Monitoring, Frontend & QA)

## 1. Quality Assurance (QA) Test Cases

| Test ID | Module | Test Scenario | Steps | Expected Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Frontend / Auth | User Login & Role Access | Open web dashboard, enter valid patient/doctor credentials, and submit. | User is authenticated and redirected to the appropriate role dashboard. | Pass |
| **TC-02** | Appointments | Book Appointment | Log in as a patient, select an available doctor and time slot, and confirm booking. | Appointment is saved in the database and appears in both patient and doctor schedules. | Pass |
| **TC-03** | Video Service | Join Video Consultation | Click "Join Consultation" at the scheduled appointment time from the browser. | Web dashboard connects to the Dockerized video consultation service smoothly. | Pass |
| **TC-04** | Backend API | REST API Health & Endpoints | Execute requests in `api-test.http` against backend endpoints via Nginx reverse proxy. | All endpoints return valid HTTP status codes (`200`/`201`) within `< 500 ms`. | Pass |
| **TC-05** | Scalability (K8s) | Horizontal Pod Autoscaling | Simulate concurrent user traffic against the API and frontend services. | Kubernetes HPA automatically scales pods without dropping requests (`< 1%` error rate). | Pass |

## 2. Monitoring & Observability (Prometheus & Grafana)

- **Metrics Collection:** Prometheus scrapes real-time metrics from backend services, Nginx, and Kubernetes containers.
- **Visualization:** Grafana dashboards monitor key KPIs including:
  - System uptime (`>= 99%`)
  - API response latency (`< 500 ms` for 95% of requests)
  - Container CPU and memory utilization during normal and peak loads.