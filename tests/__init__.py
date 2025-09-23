#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Package
Vergi Hatırlatıcı Bot Test Suite

Bu package tüm test modüllerini ve utilities'leri içerir.
"""

import sys
import os
import logging
from pathlib import Path

# Test package metadata
__version__ = "1.0.0"
__author__ = "Taha Furkan ŞEN"
__description__ = "Vergi Hatırlatıcı Bot Test Suite"

# Proje root dizinini sys.path'e ekle
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Test konfigürasyonu
TEST_CONFIG = {
    "timeout": 30,
    "slow_test_threshold": 5.0,
    "coverage_threshold": 80,
    "test_data_dir": PROJECT_ROOT / "tests" / "data",
    "fixtures_dir": PROJECT_ROOT / "tests" / "fixtures",
    "logs_dir": PROJECT_ROOT / "logs",
    "reports_dir": PROJECT_ROOT / "reports"
}

# Test ortamı için environment variables
TEST_ENV_VARS = {
    "BOT_TOKEN": "test_token_123456789",
    "DB_HOST": "localhost", 
    "DB_USER": "test_user",
    "DB_PASSWORD": "test_password",
    "DB_NAME": "test_vergi_bot_db"
}

def setup_test_environment():
    """Test ortamını hazırla"""
    # Environment variables'ları ayarla
    for key, value in TEST_ENV_VARS.items():
        if key not in os.environ:
            os.environ[key] = value
    
    # Test dizinlerini oluştur
    for dir_path in [TEST_CONFIG["logs_dir"], TEST_CONFIG["reports_dir"]]:
        dir_path.mkdir(exist_ok=True)
    
    # Test logging'ini yapılandır
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(TEST_CONFIG["logs_dir"] / "test.log"),
            logging.StreamHandler(sys.stdout)
        ]
    )

def get_test_data_path(filename: str) -> Path:
    """Test data dosyasının tam path'ini döndür"""
    return TEST_CONFIG["test_data_dir"] / filename

def get_fixture_path(filename: str) -> Path:
    """Fixture dosyasının tam path'ini döndür"""
    return TEST_CONFIG["fixtures_dir"] / filename

# Test başlangıcında otomatik setup
setup_test_environment()

# Test modüllerinin import edilmesi için
from tests import conftest
from tests.fixtures import test_data, sample_html

# Test utilities
__all__ = [
    "TEST_CONFIG",
    "TEST_ENV_VARS", 
    "setup_test_environment",
    "get_test_data_path",
    "get_fixture_path"
]