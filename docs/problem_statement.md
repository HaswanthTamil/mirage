# Title: Synthetic Multimodal Benchmark Generation and Evaluation Platform

Modern multimodal AI models can interpret images, charts, text, spatial relationships, and visual patterns, but evaluating their capabilities reliably remains difficult. Existing benchmarks often rely on static datasets, making it harder to generate controlled, reproducible tests across different visual reasoning capabilities.

We propose a platform that allows users to create synthetic visual challenges and evaluate locally hosted multimodal AI models against them.

The platform consists of two independent engines:

## Engine 1 — Visual Challenge Generator

Users define a visual challenge by specifying its domain, difficulty, visual data, question, and expected answer. The engine procedurally renders the visual data into a standardized image and packages it with the user-authored question and ground-truth answer.

It supports multiple domains, including chart reasoning, OCR, object recognition, spatial reasoning, and pattern recognition. Challenge generation is deterministic and does not rely on AI.

## Engine 2 — Multimodal Evaluation Engine

Users select an installed vision-capable Ollama model and submit a collection of generated challenges. The engine sends each image-question pair to the selected model, collects its response, normalizes the answer, and compares it against the ground truth using deterministic scoring.

It produces domain-wise and difficulty-wise accuracy, aggregate scores, inference latency, failure statistics, and evaluation reports.

## Core objective: Provide a reproducible, extensible framework for generating controlled visual challenges and measuring the performance of locally hosted multimodal AI models.
