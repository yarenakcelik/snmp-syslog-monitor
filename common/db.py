"""Ortak veritabani baglantisi (SNMP ve Syslog ikisi de kullanir).

Ne yapar: .env dosyasindaki bilgilerle PostgreSQL'e (netmon) baglanti acar.
Sifre kodda degil .env'de durur; .env GitHub'a gonderilmez.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

# Bağlantı bilgileri kodda değil, proje kökündeki .env dosyasında durur.
# .env .gitignore'da olduğu için şifre GitHub'a gitmez.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def get_connection():
    """PostgreSQL'e yeni bir bağlantı açar.

    autocommit=True: her komut kendi başına kalıcı olur. Birden fazla komutun
    "ya hep ya hiç" çalışması gerektiğinde `with conn.transaction():` kullanılır.
    """
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "netmon"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        autocommit=True,
    )
