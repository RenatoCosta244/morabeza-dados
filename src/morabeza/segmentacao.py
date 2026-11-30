"""Laboratório 8 (Sessão 12): segmentação dos clientes da Morabeza.

Calcula indicadores RFM por cliente (recência, frequência, valor), agrupa os clientes
com K-means e resume cada grupo para que a direção o consiga interpretar.
"""
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERICAS = ["recencia", "frequencia", "valor", "ticket_medio"]
CATEGORICAS = ["tipo"]
SEMENTE = 42


def calcular_rfm(vendas: pd.DataFrame, clientes: pd.DataFrame, data_ref: str = "2026-01-01") -> pd.DataFrame:
    """Uma linha por cliente com compras: recencia (dias desde a última compra até data_ref),
    frequencia (número de compras), valor (faturação total), ticket_medio e tipo."""
    # TODO 1: cria a coluna total = quantidade * preco_unitario (usa vendas.assign).
    # TODO 2: agrupa por cliente_id e calcula com agg: ultima (data máxima),
    #         frequencia (contagem de venda_id) e valor (soma do total).
    # TODO 3: recencia = (pd.Timestamp(data_ref) - ultima) em dias (.dt.days);
    #         ticket_medio = valor / frequencia, arredondado a 1 casa.
    # TODO 4: junta o tipo de cada cliente (join com clientes.set_index("cliente_id")[["tipo"]])
    #         e devolve só as colunas NUMERICAS + CATEGORICAS.
    colunatotal = vendas.assign(total=vendas["quantidade"] * vendas["preco_unitario"])
    agrupado = colunatotal.groupby("cliente_id").agg(ultima=("data", "max"), frequencia=("venda_id", "count"), valor=("total", "sum"))
    agrupado["recencia"] = (pd.Timestamp(data_ref) - agrupado["ultima"]).dt.days
    agrupado["ticket_medio"] = (agrupado["valor"] / agrupado["frequencia"]).round(1)
    rfm = agrupado.join(clientes.set_index("cliente_id")[["tipo"]], how="left")
    return rfm[NUMERICAS + CATEGORICAS]


def criar_preprocessador() -> ColumnTransformer:
    """Normaliza as colunas numéricas e codifica o tipo de cliente em colunas 0/1."""
    # TODO 5: ColumnTransformer com dois passos:
    #         ("numericas", StandardScaler(), NUMERICAS) e
    #         ("categoricas", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS)
    return ColumnTransformer([("numericas", StandardScaler(), NUMERICAS), ("categoricas", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS)])


def avaliar_k(rfm: pd.DataFrame, ks=range(2, 9)) -> pd.DataFrame:
    """Para cada k, a inércia (método do cotovelo) e o coeficiente de silhueta."""
    # TODO 6: transforma o rfm com o pré-processador (fit_transform) e, para cada k,
    #         treina KMeans(n_clusters=k, n_init=10, random_state=SEMENTE).
    #         Guarda {"k": k, "inercia": km.inertia_, "silhueta": silhouette_score(X, km.labels_)}
    #         numa lista e devolve pd.DataFrame(lista).
    rfm = criar_preprocessador().fit_transform(rfm)
    resultados = []
    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=SEMENTE)
        km.fit(rfm)
        silhueta = silhouette_score(rfm, km.labels_)
        resultados.append({"k": k, "inercia": km.inertia_, "silhueta": silhueta})
    return pd.DataFrame(resultados)


def segmentar(rfm: pd.DataFrame, k: int) -> pd.Series:
    """Rótulo de segmento (0 a k-1) para cada cliente, com um Pipeline pré-processamento + K-means."""
    # TODO 7: Pipeline com ("prep", criar_preprocessador()) e
    #         ("kmeans", KMeans(n_clusters=k, n_init=10, random_state=SEMENTE)).
    #         Devolve pd.Series(modelo.fit_predict(rfm), index=rfm.index, name="segmento").
    modelo = Pipeline([("prep", criar_preprocessador()), ("kmeans", KMeans(n_clusters=k, n_init=10, random_state=SEMENTE))])
    return pd.Series(modelo.fit_predict(rfm), index=rfm.index, name="segmento")


def perfil_segmentos(rfm: pd.DataFrame, segmentos: pd.Series) -> pd.DataFrame:
    """Média das variáveis numéricas, número de clientes e % de HORECA em cada segmento."""
    # TODO 8: junta ao rfm as colunas segmento e horeca (tipo == "HORECA") com assign,
    #         agrupa por segmento e calcula: clientes (size), médias de recencia, frequencia,
    #         valor e ticket_medio, e pct_horeca (média de horeca × 100). Arredonda a 1 casa.
    rfm = rfm.assign(segmento=segmentos, horeca=(rfm["tipo"] == "HORECA").astype(int))
    perfil = rfm.groupby("segmento").agg(clientes=("recencia", "size"), recencia=("recencia", "mean"), frequencia=("frequencia", "mean"),
                                        valor=("valor", "mean"), ticket_medio=("ticket_medio", "mean"), pct_horeca=("horeca", "mean"))
    perfil["pct_horeca"] *= 100
    perfil = perfil.round(1)
    return perfil


# ---------------------------------------------------------------- Extensão (opcional)

def pca_2d(rfm: pd.DataFrame) -> tuple[pd.DataFrame, list[float]]:
    """Coordenadas dos clientes nas 2 primeiras componentes principais e a variância explicada de cada uma."""
    # EXTENSÃO: transforma com o pré-processador, aplica PCA(n_components=2, random_state=SEMENTE)
    #           e devolve (DataFrame com colunas pc1 e pc2, lista com a variância explicada arredondada a 3 casas).
    rfm_transformado = criar_preprocessador().fit_transform(rfm)
    pca = PCA(n_components=2, random_state=SEMENTE)
    coords = pca.fit_transform(rfm_transformado)
    coords_df = pd.DataFrame(coords, columns=["pc1", "pc2"], index=rfm.index)
    var_explicada = pca.explained_variance_ratio_.round(3).tolist()
    return coords_df, var_explicada


def grafico_segmentos(coords: pd.DataFrame, segmentos: pd.Series, caminho: str) -> None:
    """Gráfico de dispersão dos clientes nas duas componentes, com uma cor por segmento, gravado em PNG."""
    # EXTENSÃO: com matplotlib, um scatter por segmento (pc1 no eixo x, pc2 no eixo y),
    #           legenda, títulos dos eixos, e fig.savefig(caminho). Usa matplotlib.use("Agg") para gravar sem abrir janela.
    plt.figure(figsize=(8, 6))
    for segmento in segmentos.unique():
        plt.scatter(coords.loc[segmentos == segmento, "pc1"], coords.loc[segmentos == segmento, "pc2"], label=f"Segmento {segmento}")
    plt.xlabel("Componente Principal 1")
    plt.ylabel("Componente Principal 2")
    plt.title("Segmentação de Clientes")
    plt.legend()
    plt.savefig(caminho)
    plt.close()
