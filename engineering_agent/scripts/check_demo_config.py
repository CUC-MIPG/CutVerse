#!/usr/bin/env python3
"""
Configuration checker for Workflow Demo Creation feature.
Run this script to verify your setup is correct.
"""

import os
import sys
import requests
from pathlib import Path

def check_color(success: bool) -> str:
    """Return colored status indicator"""
    return "✅" if success else "❌"

def check_file_exists(file_path: Path, description: str) -> bool:
    """Check if a file exists"""
    exists = file_path.exists()
    print(f"{check_color(exists)} {description}: {file_path}")
    return exists

def check_env_var(file_path: Path, var_name: str) -> tuple[bool, str]:
    """Check if environment variable is set in .env file"""
    if not file_path.exists():
        return False, "File not found"
    
    try:
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith(var_name + "="):
                    value = line.split("=", 1)[1].strip()
                    return True, value
    except Exception as e:
        return False, str(e)
    
    return False, "Variable not found"

def check_url_accessible(url: str, timeout: int = 5) -> tuple[bool, str]:
    """Check if a URL is accessible"""
    try:
        response = requests.get(url, timeout=timeout)
        return True, f"Status {response.status_code}"
    except requests.exceptions.ConnectionError:
        return False, "Connection refused"
    except requests.exceptions.Timeout:
        return False, "Timeout"
    except Exception as e:
        return False, str(e)

def main():
    print("=" * 60)
    print("Workflow Demo Creation - Configuration Checker")
    print("=" * 60)
    print()
    
    # Get project root
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    
    print("📁 Project Structure")
    print("-" * 60)
    
    # Check frontend structure
    frontend_dir = project_root / "frontend"
    frontend_env = frontend_dir / ".env"
    frontend_env_example = frontend_dir / ".env_example"
    
    check_file_exists(frontend_dir, "Frontend directory")
    check_file_exists(frontend_env_example, "Frontend .env_example")
    has_frontend_env = check_file_exists(frontend_env, "Frontend .env (required)")
    
    # Check backend structure
    backend_dir = project_root / "backend"
    backend_env = backend_dir / ".env"
    backend_env_example = backend_dir / "env.example"
    
    print()
    check_file_exists(backend_dir, "Backend directory")
    check_file_exists(backend_env_example, "Backend env.example")
    has_backend_env = check_file_exists(backend_env, "Backend .env (required)")
    
    print()
    print("⚙️  Configuration Values")
    print("-" * 60)
    
    # Check frontend configuration
    if has_frontend_env:
        exists, api_url = check_env_var(frontend_env, "VITE_API_URL")
        print(f"{check_color(exists)} Frontend VITE_API_URL: {api_url if exists else 'NOT SET'}")
        
        exists, engine_url = check_env_var(frontend_env, "VITE_LOCAL_ENGINE_URL")
        print(f"{check_color(exists)} Frontend VITE_LOCAL_ENGINE_URL: {engine_url if exists else 'NOT SET'}")
        
        exists, supabase_url = check_env_var(frontend_env, "VITE_SUPABASE_URL")
        print(f"{check_color(exists)} Frontend VITE_SUPABASE_URL: {supabase_url if exists else 'NOT SET'}")
    else:
        print(f"⚠️  Create {frontend_env} based on .env_example")
        api_url = "http://localhost:8001"  # default
    
    print()
    
    # Check backend configuration
    if has_backend_env:
        exists, backend_port = check_env_var(backend_env, "BACKEND_PORT")
        print(f"{check_color(exists)} Backend BACKEND_PORT: {backend_port if exists else 'NOT SET'}")
        
        exists, demo_parser = check_env_var(backend_env, "DEMO_PARSER_URL")
        print(f"{check_color(exists)} Backend DEMO_PARSER_URL: {demo_parser if exists else 'NOT SET'}")
        
        exists, s3_bucket = check_env_var(backend_env, "S3_BUCKET_NAME")
        print(f"{check_color(exists)} Backend S3_BUCKET_NAME: {s3_bucket if exists else 'NOT SET'}")
    else:
        print(f"⚠️  Create {backend_env} based on env.example")
    
    print()
    print("🔌 Service Connectivity")
    print("-" * 60)
    
    # Check if backend API is accessible
    if has_frontend_env:
        _, api_url_value = check_env_var(frontend_env, "VITE_API_URL")
        if api_url_value and api_url_value != "File not found":
            accessible, status = check_url_accessible(api_url_value)
            print(f"{check_color(accessible)} Backend API ({api_url_value}): {status}")
        else:
            api_url_value = "http://localhost:8001"
            accessible, status = check_url_accessible(api_url_value)
            print(f"{check_color(accessible)} Backend API (default {api_url_value}): {status}")
    
    # Check if Demo Parser is accessible (if configured)
    if has_backend_env:
        exists, demo_parser_url = check_env_var(backend_env, "DEMO_PARSER_URL")
        if exists and demo_parser_url not in ["Variable not found", "File not found"]:
            accessible, status = check_url_accessible(demo_parser_url)
            print(f"{check_color(accessible)} Demo Parser ({demo_parser_url}): {status}")
    
    print()
    print("=" * 60)
    print("📋 Summary")
    print("=" * 60)
    
    issues = []
    
    if not has_frontend_env:
        issues.append("Create frontend/.env file (copy from .env_example)")
    
    if not has_backend_env:
        issues.append("Create backend/.env file (copy from env.example)")
    
    if issues:
        print("\n⚠️  Issues found:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
        print("\n💡 Tip: Copy the example files and update the values:")
        print(f"   cp {frontend_env_example} {frontend_env}")
        print(f"   cp {backend_env_example} {backend_env}")
    else:
        print("\n✅ Configuration files are present!")
        print("\n💡 Next steps:")
        print("  1. Make sure backend service is running: cd backend && python -m uvicorn app.main:app --reload")
        print("  2. Make sure frontend is running: cd frontend && npm run dev")
        print("  3. Check the troubleshooting guide: docs/WORKFLOW_DEMO_TROUBLESHOOTING.md")
    
    print()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


