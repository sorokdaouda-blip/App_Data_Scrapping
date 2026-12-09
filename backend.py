"""BACKEND : scraping Selenium, nettoyage et base SQLite.

C'est ici que se trouve le code écrit en cours (notebook) :
  1. Réglages           (nom de la base, tables, colonnes)
  2. Navigateur         (get_driver)
  3. Scraping Selenium  (boucle sur les pages 1 -> nb_pages)
  4. Nettoyage
  5. Base SQLite        (enregistrer / lire)
"""
import shutil
import sqlite3
import time

import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

# =====================================================================
# 1. RÉGLAGES  (mêmes noms de tables et de colonnes que dans le notebook)
# =====================================================================
DB_FILE = "Project_DataCollection.db"

SOURCES = {
    "Dakar-Auto": {
        "table": "Dakar_auto",
        "max_pages": 2780,   # dernière page du site
        "columns": ["brand", "model", "year", "condiction", "price", "mileage",
                    "transmission", "fuel_type", "owner", "image_url", "vehicle_category"],
    },
    "Gaaraas": {
        "table": "Gaaraas_auto",
        "max_pages": 100,
        "columns": ["year", "brand", "model", "price", "mileage",
                    "gearbox_type", "region_of_sale"],
    },
}

# =====================================================================
# 2. NAVIGATEUR
# =====================================================================
def get_driver():
    """Chrome sans fenêtre (headless) : fonctionne sur ton PC et sur Streamlit Cloud."""
    options = Options()
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                "--disable-gpu", "--window-size=1920,1080"):
        options.add_argument(arg)
    chromium = shutil.which("chromium") or shutil.which("chromium-browser")
    chromedriver = shutil.which("chromedriver")
    if chromium and chromedriver:                     # Streamlit Cloud (Linux)
        options.binary_location = chromium
        return webdriver.Chrome(service=Service(chromedriver), options=options)
    return webdriver.Chrome(options=options)          # ton PC


# =====================================================================
# 3. SCRAPING SELENIUM  (code du notebook ; nb_pages vient du champ "Page indexes")
# =====================================================================
def scrape_dakar_auto(nb_pages, progress=None):
    driver = get_driver()
    dakar_auto = pd.DataFrame()
    try:
        for page_index in range(1, nb_pages + 1):

            url = f'https://dakar-auto.com/senegal/voitures-4?&page={page_index}'
            driver.get(url)
            time.sleep(1)
            containers = driver.find_elements(By.CSS_SELECTOR, 'div.listing-card')

            data = []
            for container in containers:
                try:
                    # Title : brand , model , year
                    title = container.find_element(By.CLASS_NAME, 'listing-card__header__title.mb-md-2.mb-0').text.split()

                    dictionnary = {
                        'brand': title[0],
                        'model': " ".join(title[1:-1]),
                        'year': title[-1],
                        'condiction': container.find_element(By.CLASS_NAME, 'badge.badge-pill.badge-primary.ml-2').text,
                        'price': "".join(container.find_element(By.CLASS_NAME, 'listing-card__header__price.font-weight-bold.text-uppercase.mb-0').text.split()[:-2]),
                        'mileage': "".join(container.find_elements(By.CSS_SELECTOR, 'ul.listing-card__attribute-list.list-inline.mb-0 li')[1].text.split()[0]),
                        'transmission': container.find_elements(By.CSS_SELECTOR, 'ul.listing-card__attribute-list.list-inline.mb-0 li')[2].text,
                        'fuel_type': container.find_elements(By.CSS_SELECTOR, 'ul.listing-card__attribute-list.list-inline.mb-0 li')[3].text,
                        'owner': " ".join(container.find_element(By.CLASS_NAME, 'time-author.m-0').text.split()[1:]),
                        'image_url': container.find_element(By.TAG_NAME, 'img').get_attribute('src'),
                        'vehicle_category': " ".join(container.find_element(By.CLASS_NAME, 'listing-card__header__category.font-weight-lighter.mb-1').text.split()[:-1]),
                    }
                    data.append(dictionnary)
                except Exception:
                    pass
            DF = pd.DataFrame(data)
            dakar_auto = pd.concat([dakar_auto, DF], axis=0).reset_index(drop=True)
            if progress:
                progress(page_index / nb_pages)
    finally:
        driver.quit()
    return dakar_auto


def scrape_gaaraas(nb_pages, progress=None):
    driver = get_driver()
    data_gaaraas = pd.DataFrame()
    try:
        for page_index in range(1, nb_pages + 1):

            url = f'https://www.gaaraas.com/fr/users/dakar-auto?page={page_index}'
            driver.get(url)
            time.sleep(1)
            containers_g = driver.find_elements(By.CSS_SELECTOR, 'a.common-ad-card')

            data = []
            for container_g in containers_g:
                try:
                    title = container_g.find_element(By.CSS_SELECTOR, '.specification-section h4').text.split()
                    dictionnary = {
                        'year': title[0],
                        'brand': " ".join(title[1:-1]),
                        'model': title[-1],
                        'price': container_g.find_element(By.CLASS_NAME, 'price').text.strip(),
                        'mileage': "".join(container_g.find_element(By.CSS_SELECTOR, '.ad-vehicle-mileage .value').text.split()[:-1]),
                        'gearbox_type': container_g.find_element(By.CSS_SELECTOR, '.ad-vehicle-engine .transmission').text,
                        'region_of_sale': container_g.find_element(By.CLASS_NAME, 'location').text,
                    }
                    data.append(dictionnary)
                except Exception:
                    pass
            DF = pd.DataFrame(data)
            data_gaaraas = pd.concat([data_gaaraas, DF], axis=0).reset_index(drop=True)
            if progress:
                progress(page_index / nb_pages)
    finally:
        driver.quit()
    return data_gaaraas


def scrape(source, nb_pages, progress=None):
    """Lance le bon scraper selon la source choisie."""
    if source == "Dakar-Auto":
        return scrape_dakar_auto(nb_pages, progress)
    return scrape_gaaraas(nb_pages, progress)


# =====================================================================
# 4. NETTOYAGE
# =====================================================================
def to_num(serie):
    """'2 300 000' -> 2300000.0 ; texte illisible -> NaN.
    (Le prix de Gaaraas contient des espaces : to_numeric seul le transformait en NaN.)"""
    if pd.api.types.is_numeric_dtype(serie):
        return serie.astype("float64")
    texte = serie.astype("string").str.replace(r"\D", "", regex=True)
    return pd.to_numeric(texte, errors="coerce").astype("float64")


def clean(df, source):
    """Nettoyage commun : colonnes, doublons, types numériques, marque."""
    df = df.reindex(columns=SOURCES[source]["columns"]).copy()
    df = df.drop_duplicates()
    for col in ("year", "price", "mileage"):
        df[col] = to_num(df[col])
    df["brand"] = df["brand"].astype("string").str.strip().str.title()
    return df.drop_duplicates().reset_index(drop=True)


# =====================================================================
# 5. BASE SQLITE
# =====================================================================
def load_table(source):
    """Lit la table de la source (vide si elle n'existe pas encore)."""
    cfg = SOURCES[source]
    try:
        with sqlite3.connect(DB_FILE) as conn:
            df = pd.read_sql_query(f"SELECT * FROM {cfg['table']}", conn)
    except Exception:
        return pd.DataFrame(columns=cfg["columns"])
    return clean(df, source)


def save_to_db(df, source):
    """Ajoute les nouvelles lignes à la table, sans créer de doublons."""
    cfg = SOURCES[source]
    full = pd.concat([load_table(source), clean(df, source)], ignore_index=True)
    full = full.drop_duplicates().reset_index(drop=True)
    with sqlite3.connect(DB_FILE) as conn:
        full.to_sql(cfg["table"], conn, if_exists="replace", index=False)
    return len(full)
