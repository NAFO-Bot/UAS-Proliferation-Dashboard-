import streamlit as st
import pandas as pd
import networkx as nx
import pydeck as pdk
from pyvis.network import Network
from streamlit.components.v1 import html
from coords import country_coords

st.set_page_config(page_title="Global UAS Proliferation Dashboard", layout="wide")

@st.cache_data
def load_data():
    return pd.read_excel(
        "data.xlsx",
        sheet_name="Full Data Set"
    )

df = load_data()
df.columns = (
    df.columns
    .str.strip()
    .str.replace(r"\s+", " ", regex=True)
)

recipient_type = {
    "Lebanon (Hezbollah)": "Proxy",
    "Yemen (Houthi)": "Proxy",
    "Palestine (Hamas)": "Proxy",
    "Palestine (Palestinian Islamic Jihad)": "Proxy",
    "Iraq (PMF)": "Militia",
    "Libya (LNA)": "Militia"
}

type_colors = {
    "State": [0,102,255],
    "Proxy": [220,53,69],
    "Militia": [255,165,0],
    "Non-State": [128,0,128]
}

st.title("Global UAS Proliferation Dashboard")

suppliers = sorted(df["Supplier"].dropna().astype(str).unique())
supplier = st.sidebar.selectbox("Supplier", suppliers)

filtered = df[df["Supplier"] == supplier].copy()

filtered["Year of First Delivery"] = pd.to_numeric(
    filtered["Year of First Delivery"], errors="coerce"
)

max_year = int(filtered["Year of First Delivery"].fillna(2025).max())
year = st.sidebar.slider("Show up to year", 1980, max_year, max_year)

filtered = filtered[
    filtered["Year of First Delivery"].fillna(0) <= year
]

platforms = sorted(filtered["Paltform Model"].dropna().astype(str).unique())

selected_platforms = st.sidebar.multiselect(
    "Platform Filter",
    platforms,
    default=platforms
)

filtered = filtered[
    filtered["Paltform Model"].isin(selected_platforms)
]

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Network", "Map", "Analysis", "Data", "Globe"]
)

with tab1:
    G = nx.Graph()

    G.add_node(supplier, color="red", size=50)

    for _, row in filtered.iterrows():
        model = str(row["Paltform Model"])
        recipient = str(row["Seeker"])

        G.add_node(model, color="orange")
        G.add_node(recipient, color="skyblue")

        G.add_edge(supplier, model)
        G.add_edge(model, recipient)

    for node in G.nodes():
        G.nodes[node]["size"] = G.degree(node) * 4 + 10

    net = Network(height="900px", width="100%")
    net.from_nx(G)
    net.repulsion()

    net.save_graph("network.html")

    with open("network.html", "r", encoding="utf-8") as f:
        html(f.read(), height=900)

with tab2:
    arc_data = []

    for _, row in filtered.iterrows():
        recipient = str(row["Seeker"]).strip()

        if recipient not in country_coords:
            continue

        actor_type = recipient_type.get(recipient, "State")
        color = type_colors.get(actor_type, type_colors["Non-State"])

        arc_data.append({
            "from_lon": country_coords[supplier][0] if supplier in country_coords else 51.3890,
            "from_lat": country_coords[supplier][1] if supplier in country_coords else 35.6892,
            "to_lon": country_coords[recipient][0],
            "to_lat": country_coords[recipient][1],
            "recipient": recipient,
            "platform": row["Paltform Model"],
            "year": row["Year of First Delivery"],
            "color": color
        })

    arc_df = pd.DataFrame(arc_data)

    if not arc_df.empty:
        deck = pdk.Deck(
            map_style="dark",
            layers=[
                pdk.Layer(
                    "ArcLayer",
                    arc_df,
                    get_source_position="[from_lon, from_lat]",
                    get_target_position="[to_lon, to_lat]",
                    get_source_color="[color]",
                    get_target_color="[color]",
                    pickable=True,
                ),
                pdk.Layer(
                    "ScatterplotLayer",
                    arc_df,
                    get_position="[to_lon, to_lat]",
                    get_fill_color="[color]",
                    get_radius=150000,
                )
            ],
            initial_view_state=pdk.ViewState(latitude=20, longitude=20, zoom=1.5)
        )
        st.pydeck_chart(deck)

with tab3:
    if len(filtered):
        G2 = nx.Graph()
        for _, row in filtered.iterrows():
            G2.add_edge(str(row["Supplier"]), str(row["Seeker"]))

        centrality = nx.degree_centrality(G2)
        st.dataframe(
            pd.DataFrame(
                centrality.items(),
                columns=["Node", "Centrality"]
            ).sort_values("Centrality", ascending=False),
            use_container_width=True
        )

with tab4:
    st.dataframe(filtered, use_container_width=True)

with tab5:
    try:
        with open("iran_globe.html", "r", encoding="utf-8") as f:
            html(f.read(), height=900)
    except FileNotFoundError:
        st.info("Save your globe HTML as iran_globe.html in the project folder.")
