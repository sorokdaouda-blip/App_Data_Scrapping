"""FRONT : application Streamlit  —  lancer avec :  streamlit run app.py

Le scraping, le nettoyage et la base SQLite sont dans backend.py.
Ici : style, menu à gauche et les 4 pages (scraping, téléchargement, dashboard, évaluation).
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import backend

# =====================================================================
# RÉGLAGES
# =====================================================================
RAW_DIR = Path("data_scrapping")   # CSV bruts de Web Scraper

KOBO_URL = "https://ee.kobotoolbox.org/x/kDZF8bOD"                       # <-- ton lien Kobo
GOOGLE_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSfqhQO0_DIK7tj0jrGzJKGKzzZGPw_5QCWDUEZbLBQzFuHtUg/viewform?usp=dialog"  # <-- ton lien Google Forms

# Colonnes utilisées par le dashboard pour chaque source
VIEW = {
    "Dakar-Auto": {"gearbox": "transmission", "donuts": ["vehicle_category", "fuel_type", "condiction"]},
    "Gaaraas": {"gearbox": "gearbox_type", "donuts": ["region_of_sale"]},
}
LABELS = {"brand": "Marque", "model": "Modèle", "year": "Année", "condiction": "État",
          "price": "Prix (FCFA)", "mileage": "Kilométrage (km)", "transmission": "Boîte",
          "gearbox_type": "Boîte", "fuel_type": "Carburant", "owner": "Vendeur",
          "image_url": "Image", "vehicle_category": "Catégorie", "region_of_sale": "Région"}

COLORS = ["#14B8A6", "#6366F1", "#F59E0B", "#EC4899", "#22C55E",
          "#38BDF8", "#F97316", "#A78BFA", "#EAB308", "#94A3B8"]

CSS = """
<style>
.block-container {padding-top: 1.5rem; max-width: 1300px;}
footer {visibility: hidden;}
.hero {background: linear-gradient(135deg,#0F766E,#4F46E5); border-radius: 18px;
       padding: 26px 32px; margin-bottom: 22px; box-shadow: 0 10px 30px rgba(0,0,0,.35);}
.hero h1 {margin:0; font-size:2rem; color:#fff;}
.hero p {margin:6px 0 0; color:#E0E7FF;}
.kpi {background:#1E293B; border:1px solid #334155; border-left:5px solid #14B8A6;
      border-radius:14px; padding:16px 18px;}
.kpi .l {color:#94A3B8; font-size:.8rem; text-transform:uppercase; letter-spacing:.06em;}
.kpi .v {color:#F8FAFC; font-size:1.7rem; font-weight:700; margin-top:4px;}
.kpi .s {color:#14B8A6; font-size:.8rem;}
.stButton>button, .stDownloadButton>button, .stLinkButton>a {border-radius:10px; font-weight:600;}
</style>
"""

# =====================================================================
# OUTILS D'AFFICHAGE
# =====================================================================
def kpi(label, value, sub=""):
    st.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div>'
                f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


def fmt(v):
    return "—" if pd.isna(v) else f"{v:,.0f}".replace(",", " ")


def style(fig, height=380):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", height=height, colorway=COLORS,
                      margin=dict(l=10, r=10, t=50, b=10), legend_title_text="")
    return fig


# =====================================================================
# PAGES
# =====================================================================
def page_scrape(source, nb_pages):
    st.subheader(f"Scraping {source} with Selenium")
    st.write(f"The scraper iterates through pages **1 through {nb_pages}**, cleans the data "
             ", and then adds it to the SQLite database.")
    if not st.button("🚀 Start scraping", type="primary"):
        return
    bar = st.progress(0.0, text="Scraping in progress…")
    try:
        raw = backend.scrape(source, nb_pages, progress=lambda p: bar.progress(p))
    except Exception as e:
        bar.empty()
        st.error(f"Error during scraping : {e}")
        return
    bar.empty()
    df = backend.clean(raw, source)
    total = backend.save_to_db(df, source)
    st.success(f"Completed. The database now contains {total} rows for {source}.")
    st.markdown(f"**Dimensions of the scraped data :** {df.shape[0]} rows and {df.shape[1]} columns.")
    st.dataframe(df, width="stretch")
    st.download_button("⬇️ Download these data (CSV)", df.to_csv(index=False).encode("utf-8"),
                       file_name=f"{source}_scrape.csv", mime="text/csv")


def page_download():
    st.subheader("Raw data (Web scraper, unprocessed)")
    files = sorted(RAW_DIR.glob("*.csv"))
    if not files:
        st.info("There are no CSV files in the data_scrapping/.")
        return
    for path in files:
        df = pd.read_csv(path)
        with st.expander(f"📄 {path.name}  ·  {df.shape[0]} rows × {df.shape[1]} columns",
                         expanded=len(files) <= 2):
            st.dataframe(df.head(50), width="stretch", height=260)
            st.download_button("⬇️ Download", path.read_bytes(), file_name=path.name,
                               mime="text/csv", key=path.name)


def page_dashboard(source):
    view = VIEW[source]
    df = backend.load_table(source)
    st.subheader(f"Dashboard · {source}")
    if df.empty:
        st.warning("There is no data in the database for this source.")
        return
    has_price = df["price"].notna().any()
    if not has_price:
        st.warning("There is no usable price data for this source : restart the scraping "
                   "(corrected price cleaning) to see the price charts.")

    # ---- filtres ----
    with st.expander("🎛️ Filtres", expanded=True):
        c1, c2, c3 = st.columns(3)
        brands = c1.multiselect("Brand", sorted(df["brand"].dropna().unique()),
                                placeholder="All brands")
        if brands:
            df = df[df["brand"].isin(brands)]
        y = df["year"].dropna()
        if len(y) and y.min() < y.max():
            r = c2.slider("Year", int(y.min()), int(y.max()), (int(y.min()), int(y.max())))
            df = df[df["year"].isna() | df["year"].between(*r)]
        p = df["price"].dropna()
        if len(p) and p.min() < p.max():
            r = c3.slider("Price (FCFA)", int(p.min()), int(p.max()), (int(p.min()), int(p.max())))
            df = df[df["price"].isna() | df["price"].between(*r)]
    if df.empty:
        st.info("No listings match the selected filters.")
        return

    # ---- KPI ----
    top = df["brand"].mode().iat[0] if df["brand"].notna().any() else "—"
    k = st.columns(5)
    with k[0]: kpi("Advertisements", fmt(len(df)))
    with k[1]: kpi("Average Price", fmt(df["price"].mean()), "FCFA")
    with k[2]: kpi("Median Price", fmt(df["price"].median()), "FCFA")
    with k[3]: kpi("Average Kilometers", fmt(df["mileage"].mean()), "km")
    with k[4]: kpi("Top Brand", str(top), f"{df['brand'].nunique()} brands")
    st.write("")

    t1, t2, t3 = st.tabs(["📊 Overview", "💰 Prices & Mileage", "🗂️ Data"])

    with t1:
        a, b = st.columns(2)
        n = df["brand"].value_counts().head(10).sort_values().reset_index()
        n.columns = ["brand", "n"]
        a.plotly_chart(style(px.bar(n, x="n", y="brand", orientation="h",
                                    title="Top 10 brands",
                                    labels={"n": "Advertisements", "brand": ""})), width="stretch")
        yr = df["year"].dropna().astype(int).value_counts().sort_index().reset_index()
        yr.columns = ["year", "n"]
        b.plotly_chart(style(px.area(yr, x="year", y="n", title="Advertisements by year",
                                     labels={"n": "Advertisements", "year": "Year"})), width="stretch")
        donuts = [c for c in view["donuts"] if df[c].notna().any()]
        if donuts:
            for col, name in zip(st.columns(len(donuts)), donuts):
                vc = df[name].value_counts().head(8).reset_index()
                vc.columns = [name, "n"]
                col.plotly_chart(style(px.pie(vc, names=name, values="n", hole=.55,
                                              title=LABELS[name]), 340), width="stretch")

    with t2:
        top10 = df["brand"].value_counts().head(10).index
        if has_price:
            a, b = st.columns(2)
            avg = (df[df["brand"].isin(top10)].groupby("brand")["price"].mean()
                   .dropna().sort_values().reset_index())
            a.plotly_chart(style(px.bar(avg, x="price", y="brand", orientation="h",
                                        title="Average Price by Brand (Top 10)",
                                        labels={"price": "Average Price (FCFA)", "brand": ""})),
                           width="stretch")
            b.plotly_chart(style(px.histogram(df.dropna(subset=["price"]), x="price", nbins=40,
                                              title="Distribution of Prices",
                                              labels={"price": "Price (FCFA)"})), width="stretch")
            g = view["gearbox"]
            bx = df.dropna(subset=["price", g])
            if not bx.empty:
                st.plotly_chart(style(px.box(bx, x=g, y="price", color=g,
                                             title="Prices by Transmission",
                                             labels={"price": "Price (FCFA)", g: ""}), 360),
                                width="stretch")
            sc = df.dropna(subset=["price", "mileage"])
            if not sc.empty:
                sc = sc.sample(min(len(sc), 1500), random_state=1).copy()
                sc["Brand"] = sc["brand"].where(sc["brand"].isin(top10[:8]), "Others")
                st.plotly_chart(style(px.scatter(sc, x="mileage", y="price", color="Brand",
                                                 hover_data=["model", "year"], opacity=.7,
                                                 title="Mileage vs Price",
                                                 labels={"mileage": "Mileage (km)",
                                                         "price": "Price (FCFA)"}), 460),
                                width="stretch")
        else:
            st.info("Price charts not available (no prices in the data).")

    with t3:
        conf = ({"image_url": st.column_config.ImageColumn("Image")}
                if "image_url" in df.columns else None)
        st.dataframe(df, width="stretch", height=480, column_config=conf)
        st.download_button("⬇️ Export Selection (CSV)", df.to_csv(index=False).encode("utf-8"),
                           file_name=f"{source}_filtre.csv", mime="text/csv")


def page_evaluate():
    st.subheader("Give us your feedback")
    st.write("Help us improve the application by filling out one of the forms.")
    c1, c2 = st.columns(2)
    c1.link_button("📝 Kobo Form", KOBO_URL, width="stretch")
    c2.link_button("📋 Google Forms", GOOGLE_FORM_URL, width="stretch")


# =====================================================================
# PROGRAMME PRINCIPAL
# =====================================================================
#st.set_page_config(page_title="Auto Data App · Sénégal", page_icon="🚗", layout="wide")
st.set_page_config(page_title="Auto Data App · Sénégal", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

OPT_SCRAPE = "Data Scraping (Selenium)"
OPT_DOWNLOAD = "Download the raw data"
OPT_DASH = "Dashboard"
OPT_EVAL = "Evaluate the application"

with st.sidebar:
    st.header("Settings")
    option = st.radio("Options", [OPT_SCRAPE, OPT_DOWNLOAD, OPT_DASH, OPT_EVAL])
    source, nb_pages = None, 1
    if option in (OPT_SCRAPE, OPT_DASH):
        source = st.selectbox("Data Source", list(backend.SOURCES))
    if option == OPT_SCRAPE:
        nb_pages = st.number_input("Page indexes (last page)", 1,
                                   backend.SOURCES[source]["max_pages"], 2)

st.markdown('<div class="hero"><h1> Data Scraping App · Senegal</h1>'
            '<p>Scraping, Cleaning, and Analyzing Car Listings from Dakar-Auto and Gaaraas</p></div>',
            unsafe_allow_html=True)

if option == OPT_SCRAPE:
    page_scrape(source, int(nb_pages))
elif option == OPT_DOWNLOAD:
    page_download()
elif option == OPT_DASH:
    page_dashboard(source)
else:
    page_evaluate()
