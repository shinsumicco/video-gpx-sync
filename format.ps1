# Code Formatting Script
# Run all code quality tools in sequence

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Code Format & Check Started" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. isort - Organize imports
Write-Host "[1/4] isort: Organizing imports..." -ForegroundColor Yellow
python -m isort .
Write-Host "Done: isort" -ForegroundColor Green
Write-Host ""

# 2. black - Code formatter
Write-Host "[2/4] black: Formatting code..." -ForegroundColor Yellow
python -m black .
Write-Host "Done: black" -ForegroundColor Green
Write-Host ""

# 3. flake8 - Linter check
Write-Host "[3/4] flake8: Checking code style..." -ForegroundColor Yellow
python -m flake8 src main.py
Write-Host "Done: flake8" -ForegroundColor Green
Write-Host ""

# 4. mypy - Type check
Write-Host "[4/4] mypy: Type checking..." -ForegroundColor Yellow
python -m mypy src main.py
Write-Host "Done: mypy" -ForegroundColor Green
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "All processes completed!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
