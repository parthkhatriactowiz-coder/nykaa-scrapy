import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "actowiz",
}


def get_connection(database=None):

    config = DB_CONFIG.copy()

    if database:
        config["database"] = database

    return mysql.connector.connect(**config)


def create_database():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("CREATE DATABASE IF NOT EXISTS nykaa_scrapy")

    cursor.close()
    connection.close()
