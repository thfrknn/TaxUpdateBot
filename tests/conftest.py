#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pytest Configuration ve Fixtures
Test suite için global fixtures ve konfigürasyonlar
"""

import os
import sys
import pytest
import asyncio
import tempfile
import mysql.connector
from unittest.mock import Mock, MagicMock, AsyncMock, patch
from datetime import datetime, timedelta
from pathlib import Path

# Proje root dizinini sys.path'e ekle
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Project imports
from database import DatabaseConnection
from scraper import GIBScraper
from bot import VergiBot

# Test constants
TEST_DB_CONFIG = {
    'host': 'localhost',
    'user': 'test_user',
    'password': 'test_password',
    'database': 'test_vergi_bot_db',
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_unicode_ci'
}

TEST_BOT_TOKEN = "123456789:ABCDEF1234567890abcdef1234567890ABCDEF"

# Pytest configuration
def pytest_configure(config):
    """Pytest startup konfigürasyonu"""
    # Test markers tanımla
    config.addinivalue_line("markers", "unit: Unit test marker")
    config.addinivalue_line("markers", "integration: Integration test marker")
    config.addinivalue_line("markers", "slow: Slow test marker")
    config.addinivalue_line("markers", "database: Database test marker")
    config.addinivalue_line("markers", "scraper: Web scraper test marker")
    config.addinivalue_line("markers", "bot: Telegram bot test marker")
    config.addinivalue_line("markers", "requires_db: Tests requiring real database connection")
    config.addinivalue_line("markers", "requires_network: Tests requiring network access")

@pytest.fixture(scope="session")
def event_loop():
    """Session-wide event loop fixture for async tests"""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()

# Database fixtures
@pytest.fixture(scope="function")
def mock_db_connection():
    """Mock database connection fixture"""
    with patch.object(DatabaseConnection, 'connect') as mock_connect:
        mock_connect.return_value = True
        
        db = DatabaseConnection()
        db.connection = Mock()
        db.pool = Mock()
        
        # Mock cursor with dictionary=True support
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = []
        mock_cursor.fetchone.return_value = None
        mock_cursor.rowcount = 0
        mock_cursor.lastrowid = 1
        
        db.connection.cursor.return_value = mock_cursor
        db.connection.is_connected.return_value = True
        
        # Mock get_connection method
        db.get_connection = Mock(return_value=db.connection)
        
        yield db

@pytest.fixture(scope="function")
def real_test_db():
    """Gerçek test database connection (dikkatli kullan)"""
    db = DatabaseConnection()
    
    # Test database konfigürasyonu
    original_config = db.config.copy()
    db.config.update(TEST_DB_CONFIG)
    
    try:
        if db.connect():
            # Test database'ini oluştur
            db.execute_query("CREATE DATABASE IF NOT EXISTS test_vergi_bot_db")
            db.execute_query("USE test_vergi_bot_db")
            
            # Test tabloları oluştur
            create_test_tables(db)
            
            yield db
        else:
            pytest.skip("Test database bağlantısı kurulamadı")
    
    finally:
        # Cleanup
        try:
            db.execute_query("DROP DATABASE IF EXISTS test_vergi_bot_db")
            db.close_connection()
        except:
            pass
        db.config = original_config

def create_test_tables(db):
    """Test tabloları oluştur"""
    tables = [
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id BIGINT PRIMARY KEY,
            username VARCHAR(255),
            chat_id BIGINT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE,
            reminder_days INT DEFAULT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS tax_calendar (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tax_type VARCHAR(255) NOT NULL,
            deadline_date DATE NOT NULL,
            description TEXT,
            source VARCHAR(255) DEFAULT 'GİB',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS announcements (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(500) NOT NULL,
            content TEXT,
            url VARCHAR(500),
            source VARCHAR(255) DEFAULT 'GİB',
            category VARCHAR(100),
            published_date DATETIME,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS reminders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT,
            tax_calendar_id INT,
            reminder_date DATETIME,
            is_sent BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (tax_calendar_id) REFERENCES tax_calendar(id) ON DELETE CASCADE
        )
        """
    ]
    
    for table_sql in tables:
        db.execute_query(table_sql)

# Scraper fixtures
@pytest.fixture(scope="function")
def mock_scraper():
    """Mock GIBScraper fixture"""
    with patch('requests.Session') as mock_session:
        scraper = GIBScraper()
        
        # Mock HTTP responses
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'<html><body>Test content</body></html>'
        mock_response.text = '<html><body>Test content</body></html>'
        
        mock_session.return_value.get.return_value = mock_response
        scraper.session = mock_session.return_value
        
        yield scraper

@pytest.fixture
def sample_html_responses():
    """Sample HTML responses for scraper testing"""
    return {
        'gib_announcements': """
        <html>
            <div class="announcement">
                <h3><a href="/duyuru1">KDV Oranları Güncellendi</a></h3>
                <span class="date">15 Eylül 2025</span>
                <p>KDV oranlarında yapılan değişiklikler...</p>
            </div>
            <div class="announcement">
                <h3><a href="/duyuru2">Beyanname Süreleri</a></h3>
                <span class="date">14 Eylül 2025</span>
                <p>Beyanname teslim süreleri hakkında...</p>
            </div>
        </html>
        """,
        'tax_calendar': """
        <html>
            <div class="tax-event">
                <h4>Kurumlar Vergisi</h4>
                <span class="deadline">27.09.2025</span>
                <p>İkinci dönem geçici tarhiyat</p>
            </div>
        </html>
        """,
        'empty_page': '<html><body>No content</body></html>',
        'malformed_html': '<html><div><p>Unclosed tags<div><span>'
    }

@pytest.fixture
def sample_tax_data():
    """Sample tax data for testing"""
    return {
        'announcements': [
            {
                'title': 'KDV Oranları Güncellendi',
                'content': 'KDV oranlarında yapılan değişiklikler hakkında duyuru',
                'url': 'https://gib.gov.tr/duyuru1',
                'source': 'GİB Resmi',
                'date': datetime.now() - timedelta(days=1),
                'category': 'KDV'
            },
            {
                'title': 'E-Beyanname Sistemi Bakım',
                'content': 'Sistem bakım çalışmaları hakkında bilgilendirme',
                'url': 'https://dijital.gib.gov.tr/duyuru2',
                'source': 'Dijital VD',
                'date': datetime.now() - timedelta(hours=12),
                'category': 'Sistem'
            }
        ],
        'tax_events': [
            {
                'tax_type': 'KDV Beyannamesi',
                'deadline_date': datetime(2025, 9, 26),
                'description': 'Ağustos 2025 dönemi KDV beyannamesi',
                'source': 'GİB Vergi Takvimi'
            },
            {
                'tax_type': 'Muhtasar Beyanname',
                'deadline_date': datetime(2025, 9, 26),
                'description': 'Ağustos 2025 dönemi muhtasar beyanname',
                'source': 'GİB Vergi Takvimi'
            },
            {
                'tax_type': 'Kurumlar Vergisi GeÇici Tarhiyat',
                'deadline_date': datetime(2025, 9, 27),
                'description': '2025 yılı ikinci dönem kurumlar vergisi geçici tarhiyat',
                'source': 'GİB Vergi Takvimi'
            }
        ],
        'news': [
            {
                'title': 'Vergi Mükelleflerine Önemli Hatırlatma',
                'content': 'Eylül ayı vergi yükümlülükleri hakkında hatırlatma',
                'date': datetime.now() - timedelta(days=2),
                'source': 'GİB Haber',
                'category': 'Hatırlatma',
                'url': 'https://gib.gov.tr/haber1'
            }
        ]
    }

# Bot fixtures
@pytest.fixture(scope="function")
def mock_telegram_bot():
    """Mock Telegram Bot fixture"""
    with patch('telegram.ext.Application.builder') as mock_builder:
        mock_app = Mock()
        mock_bot = Mock()
        
        mock_builder.return_value.token.return_value.build.return_value = mock_app
        mock_app.bot = mock_bot
        
        yield mock_app, mock_bot

@pytest.fixture
def mock_update_context():
    """Mock Telegram Update ve Context fixtures"""
    # Mock Update object
    mock_update = Mock()
    mock_update.effective_user.id = 12345
    mock_update.effective_user.username = "test_user"
    mock_update.effective_user.first_name = "Test"
    mock_update.effective_chat.id = 67890
    mock_update.message.text = "/test"
    mock_update.message.reply_text = AsyncMock()
    
    # Mock Context object
    mock_context = Mock()
    mock_context.bot = Mock()
    
    return mock_update, mock_context

@pytest.fixture(scope="function")
def mock_vergi_bot():
    """Mock VergiBot fixture"""
    with patch.multiple(
        'bot.VergiBot',
        __init__=lambda x, token: None,
        db=Mock(),
        scraper=Mock(),
        logger=Mock()
    ):
        bot = VergiBot(TEST_BOT_TOKEN)
        bot.db = Mock()
        bot.scraper = Mock()
        bot.logger = Mock()
        bot.app = Mock()
        
        # Mock methods
        bot.start_command = AsyncMock()
        bot.help_command = AsyncMock()
        bot.updates_command = AsyncMock()
        bot.announcements_command = AsyncMock()
        bot.calendar_command = AsyncMock()
        bot.reminder_command = AsyncMock()
        bot.status_command = AsyncMock()
        bot.test_command = AsyncMock()
        bot.button_callback = AsyncMock()
        bot.handle_message = AsyncMock()
        bot.send_scheduled_reminders = AsyncMock()
        
        yield bot

# Utility fixtures
@pytest.fixture
def temp_log_dir():
    """Geçici log dizini"""
    with tempfile.TemporaryDirectory() as temp_dir:
        log_dir = os.path.join(temp_dir, 'logs')
        os.makedirs(log_dir, exist_ok=True)
        yield log_dir

@pytest.fixture
def mock_env_vars():
    """Mock environment variables"""
    env_vars = {
        'BOT_TOKEN': TEST_BOT_TOKEN,
        'DB_HOST': 'localhost',
        'DB_USER': 'test_user',
        'DB_PASSWORD': 'test_password',
        'DB_NAME': 'test_vergi_bot_db'
    }
    
    with patch.dict(os.environ, env_vars):
        yield env_vars

# Test data generators
@pytest.fixture
def user_factory():
    """User test data factory"""
    def create_user(user_id=12345, username="test_user", chat_id=67890, **kwargs):
        default_user = {
            'user_id': user_id,
            'username': username,
            'chat_id': chat_id,
            'created_at': datetime.now(),
            'is_active': True,
            'reminder_days': None
        }
        default_user.update(kwargs)
        return default_user
    return create_user

@pytest.fixture
def announcement_factory():
    """Announcement test data factory"""
    def create_announcement(title="Test Duyuru", category="Test", **kwargs):
        default_announcement = {
            'title': title,
            'content': f"{title} içeriği",
            'url': f"https://gib.gov.tr/{title.lower().replace(' ', '-')}",
            'source': 'GİB Test',
            'category': category,
            'published_date': datetime.now()
        }
        default_announcement.update(kwargs)
        return default_announcement
    return create_announcement

@pytest.fixture
def tax_event_factory():
    """Tax event test data factory"""
    def create_tax_event(tax_type="Test Vergi", days_ahead=7, **kwargs):
        default_event = {
            'tax_type': tax_type,
            'deadline_date': datetime.now() + timedelta(days=days_ahead),
            'description': f"{tax_type} test açıklaması",
            'source': 'GİB Test'
        }
        default_event.update(kwargs)
        return default_event
    return create_tax_event

# Test file utilities
@pytest.fixture
def test_data_path():
    """Test data dizini path'i"""
    data_dir = PROJECT_ROOT / "tests" / "data"
    data_dir.mkdir(exist_ok=True)
    return data_dir

@pytest.fixture
def sample_json_files(test_data_path):
    """Sample JSON dosyaları oluştur"""
    import json
    
    # Sample announcements
    announcements = [
        {
            "title": "KDV Oranları Değişikliği",
            "content": "Belirli ürün gruplarında KDV oranları değiştirilmiştir.",
            "date": "2025-09-15T10:00:00",
            "source": "GİB"
        }
    ]
    
    with open(test_data_path / "sample_announcements.json", "w", encoding="utf-8") as f:
        json.dump(announcements, f, ensure_ascii=False, indent=2)
    
    # Sample calendar
    calendar_events = [
        {
            "tax_type": "KDV Beyannamesi",
            "deadline_date": "2025-09-26",
            "description": "Ağustos dönemi KDV beyannamesi"
        }
    ]
    
    with open(test_data_path / "sample_calendar.json", "w", encoding="utf-8") as f:
        json.dump(calendar_events, f, ensure_ascii=False, indent=2)
    
    return {
        "announcements": test_data_path / "sample_announcements.json",
        "calendar": test_data_path / "sample_calendar.json"
    }

# Pytest hooks
@pytest.fixture(autouse=True)
def setup_test_logging(temp_log_dir):
    """Her test için log setup"""
    import logging
    
    # Test log konfigürasyonu
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(os.path.join(temp_log_dir, 'test.log')),
            logging.StreamHandler()
        ]
    )

@pytest.fixture(autouse=True)
def mock_sleep():
    """time.sleep'i mock'la (testleri hızlandırmak için)"""
    with patch('time.sleep'):
        yield

def pytest_runtest_setup(item):
    """Her test öncesi setup"""
    # Test başlangıç logı
    print(f"\n🧪 Running test: {item.name}")

def pytest_runtest_teardown(item):
    """Her test sonrası cleanup"""
    # Test bitiş logı
    print(f"✅ Completed test: {item.name}")

# Collection hooks
def pytest_collection_modifyitems(config, items):
    """Test collection'ı modifiye et"""
    # Slow testler için marker ekle
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(pytest.mark.slow)
        
        # Database testleri için skip condition
        if "database" in item.keywords:
            if not check_mysql_available():
                item.add_marker(pytest.mark.skip(reason="MySQL test database not available"))

def check_mysql_available():
    """MySQL test database availability kontrolü"""
    try:
        mysql.connector.connect(
            host='localhost',
            user='test_user',
            password='test_password'
        )
        return True
    except:
        return False

# Benchmark fixtures (optional)
@pytest.fixture
def benchmark_config():
    """Benchmark test konfigürasyonu"""
    return {
        "min_rounds": 5,
        "max_time": 10.0,
        "warmup": True
    }

# Performance monitoring
@pytest.fixture
def performance_monitor():
    """Performance monitoring fixture"""
    import time
    
    class PerformanceMonitor:
        def __init__(self):
            self.start_time = None
            self.end_time = None
            
        def start(self):
            self.start_time = time.perf_counter()
            
        def stop(self):
            self.end_time = time.perf_counter()
            
        @property
        def duration(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
    
    return PerformanceMonitor()

# Cleanup fixtures
@pytest.fixture(scope="session", autouse=True)
def cleanup_test_files():
    """Test sonrası cleanup"""
    yield
    
    # Test dosyalarını temizle
    cleanup_paths = [
        PROJECT_ROOT / ".coverage",
        PROJECT_ROOT / "htmlcov",
        PROJECT_ROOT / ".pytest_cache"
    ]
    
    import shutil
    for path in cleanup_paths:
        if path.exists():
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
            except:
                pass

# Error simulation fixtures
@pytest.fixture
def database_error_simulator():
    """Database error simulation için fixture"""
    class DatabaseErrorSimulator:
        @staticmethod
        def connection_error():
            return mysql.connector.Error("Connection failed")
        
        @staticmethod
        def query_error():
            return mysql.connector.Error("Query execution failed")
        
        @staticmethod
        def timeout_error():
            return mysql.connector.Error("Connection timeout")
    
    return DatabaseErrorSimulator()

@pytest.fixture
def network_error_simulator():
    """Network error simulation için fixture"""
    import requests
    
    class NetworkErrorSimulator:
        @staticmethod
        def connection_error():
            return requests.ConnectionError("Network connection failed")
        
        @staticmethod
        def timeout_error():
            return requests.Timeout("Request timeout")
        
        @staticmethod
        def http_error():
            return requests.HTTPError("HTTP error occurred")
    
    return NetworkErrorSimulator()

# Test markers için helper functions
def requires_database(func):
    """Database gerektiren testler için decorator"""
    return pytest.mark.database(pytest.mark.requires_db(func))

def requires_network(func):
    """Network gerektiren testler için decorator"""
    return pytest.mark.requires_network(func)

def slow_test(func):
    """Yavaş testler için decorator"""
    return pytest.mark.slow(func)