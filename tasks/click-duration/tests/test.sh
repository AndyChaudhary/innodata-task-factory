#!/bin/bash
mkdir -p /logs/verifier
cd /app
cp /tests/feature_tests/*.py /app/tests/
python /tests/grade.py
