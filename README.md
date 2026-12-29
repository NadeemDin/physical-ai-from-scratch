# physical-ai-from-scratch

**Build a live physical AI system end to end: a sensor rig, streaming, physics-informed anomaly detection and a transformer that learns the machine's behaviour.**

![The physical rig: ESP32, five sensors and a PWM fan](docs/images/rig-hero.jpg)


---

## What is Physical AI?

Most AI we're exposed to today works on text and images. **Physical AI** is AI that understands the physical world through sensor data such as vibration, temperature, current and speed, and then acts on what it finds.

Personally I think it's one of the most interesting areas of AI. Startups are building foundation models for sensor data, industrial AI companies are applying physics-informed "world-models" to plants and refineries and pre-trained time-series models like Amazon's Chronos are making forecasting available off the shelf.

But the hard part isn't the model. It's the **data**. Real sensor data is messy, faults are rare and labelled examples of failure hardly exist.

## What I'm building

A physical fan rig with five sensor signals (vibration, current and voltage, RPM, hub temperature and airflow temperature) and a system on top of it that:

- **Streams** readings live from the rig (ESP32 -> MQTT -> Kafka -> TimescaleDB)
- **Forecasts** the fan's next few seconds of readings from its recent behaviour and commanded speed. When reality departs from the forecast, that's an anomaly
- **Detects** anomalies using statistics, physics, clustering, Amazon Chronos-2 and a small transformer I build from scratch, **compared side by side, live**
- **Distils** a large model into a small one: Chronos-2 (the teacher) helps to train my transformer (the student). The goal is a model small and cheap enough to run live on every fan in a fleet
- **Checks against physics**: The fan affinity laws predict how speed, current and airflow should relate. Departures from them are flagged
- Lets me **label** new behaviour live, with physics-backed suggestions
- **Explains** what happened in plain English
- **Recursive learning**: Forecasts, checks against what actually happened and retrains on the new data (S3 -> Databricks) with no labels needed

### Recursive learning, safely
Retraining on its own data can teach a model that faults are normal. Two safeguards prevent that:
- **Train on healthy data only**: periods that were flagged, labelled as faults, or offline are excluded.
- **Check before going live**: a new model only replaces the current one if it still catches every known fault and forecasts at least as well. 

## Why

Most ML projects start from a downloaded dataset. This one starts from wiring sensors to a fan.

Building the rig means I **control the data**: I can physically stage real faults such as but not limited to: blocked airflow, power loss, blade obstruction. I'll know exactly when they happened and test whether each method actually catches them.

My background is in industrial data engineering: onboarding building-automation sensor data from 50+ buildings at a smart-buildings start-up. This project is the next step: going from collecting and organising machine data to building the AI that understands it. 

## Roadmap

## Roadmap

🟩 Done · 🟨 In progress · ⬜️ Not started

### Core: physical AI on a single machine
| Phase | What | Status |
| --- | --- | --- |
| 0 | Rig build and hardware docs | 🟩 |
| 1 | Docker, MQTT, TimescaleDB, live clusters, labelling UI | 🟨 |
| 2 | Kafka: every model reads the same live stream | ⬜️ |
| 3 | AWS (S3, IAM, KMS) with Terraform, and Databricks: the training pipeline | ⬜️ |
| 4 | Physics model, a small transformer distilled from Amazon Chronos-2, baselines, live comparison, explanations | ⬜️ |

### Core: scaling to a fleet
| Phase | What | Status |
| --- | --- | --- |
| S1 | Live fleet simulator and fleet dashboard | ⬜️ |
| S2 | Kubernetes: scaling, self-healing, rolling model updates | ⬜️ |
| - | White paper and dataset release | ⬜️ |

### Next: the fleet on AWS
| Phase | What | Status |
| --- | --- | --- |
| S3 | AWS EKS and CloudWatch, deployed with Terraform | ⬜️ |

## Tools and why

<!-- Filled in as each phase is built: one line per tool on why it's here -->

## Documentation

- [Hardware build](docs/00-hardware.md)
- [Phase 1: the data pipeline](docs/phase-1.md)
- [SQL queries](db/queries/README.md)
- [Build log: issues and fixes](docs/build-log.md)
- [Design decisions](docs/decisions.md)
- [Experiments and results](docs/experiments.md)

---
**Licence:** MIT