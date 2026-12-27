@echo off
rem Windows Task Scheduler uchun. Natija log.txt ga yoziladi.
cd /d "%~dp0"
py run.py >> log.txt 2>&1
