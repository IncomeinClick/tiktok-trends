#!/bin/bash
cd /root/tiktok-trends
source venv/bin/activate
python -m backend.scraper >> logs/scraper.log 2>&1
