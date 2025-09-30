import streamlit as st
import pandas as pd
import numpy as np
import joblib
import json
import re
import boto3
import fitz  
import pdfplumber
from botocore.exceptions import ClientError
import statsmodels.api as sm


# =========================================
# Configurações do aws bedrock
# =========================================
BEDROCK_REGION = 'us-east-1'
MODEL_ID = "us.anthropic.claude-3-7-sonnet-20250219-v1:0"
bedrock_client = boto3.client(service_name="bedrock-runtime", region_name=BEDROCK_REGION)

# =========================================
# Carregar modelos treinados
# =========================================
modelo_A = joblib.load("modelos/modelo_A_logit.pkl")     # probabilidade condenação
modelo_B = joblib.load("modelos/modelo_B_mixedlm.pkl")  # valor condenação
modelo_C = joblib.load("modelos/modelo_C_ols.pkl")      # tempo sentença


def extract_text_from_pdf(uploaded_file) -> str:
    """ Extrai o conteúdo de texto de um PDF usando pdfplumber """
    texto = ""
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                texto += page.extract_text() or ""
    except Exception as e:
        print(f"Erro ao extrair texto do PDF: {e}")
    return texto

def create_request_body(prompt_system: str, user_text: str, samples=None, tools=None, tool_name=None, history=False) -> dict:
    """ Cria o corpo da requisição para o modelo """
    messages = [{"role": "user", "content": [{"type": "text", "text": user_text}]}]
    if history and samples:
        messages = samples + messages
    
    request_body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 20000,
        "temperature": 0,
        "system": prompt_system,
        "messages": messages,
    }
    if tools:
        request_body["tools"] = tools
        request_body["tool_choice"] = {"type": "tool", "name": tool_name}
    return request_body


def call_claude(request_body: dict):
    """ Faz a chamada ao modelo Claude via AWS Bedrock """
    try:
        response = bedrock_client.invoke_model(modelId=MODEL_ID, body=json.dumps(request_body))
        result = json.loads(response.get("body").read())
        return result.get("content", []), result["usage"]["input_tokens"], result["usage"]["output_tokens"]
    except ClientError as err:
        print(f"Erro ao chamar o modelo: {err.response['Error']['Message']}")
        return [], 0, 0
    



def is_page_scanned(page):
    """
    Verifica se uma página é digitalizada (sem texto selecionável).
    Retorna True se for digitalizada, False se contiver texto selecionável.
    """
    # Extrair texto da página
    text = page.get_text("text").strip()
    
    if not text or len(text) < 400:  
        images = page.get_images(full=True)
        if images:  
            return True
        return False
    return False

def check_first_five_pages(pdf_path):
    """
    Verifica se as 5 primeiras páginas de um PDF são digitalizadas.
    """
    try:
        doc = fitz.open(stream=pdf_path.read(), filetype="pdf")
        num_pages = min(5, doc.page_count) 
        conta_paginas_ocr = 0
        for i in range(num_pages):
            page = doc[i]
            if is_page_scanned(page):
                conta_paginas_ocr = conta_paginas_ocr + 1        
        doc.close()
        if (conta_paginas_ocr > 2):
            return True
        return False
    except Exception as e:
        print(f"Erro ao processar o PDF: {e}")


    
 

def processar_pdf(caminho_pdf):
    prompt_text = """Você é um assistente de IA jurídico especialista em processamento de linguagem natural e em reconhecimento de entidades nomeadas.

  Você recebe o conteúdo de um processo judicial e sua função é extrair as informações solicitadas.

  Se você não encontrar alguma informação solicitada, apenas deixe o campo dela em vazio. Nunca invente informações.

  Responda na mesma língua em que a pergunta foi feita.

    """

    tools_extracao = [
  {
    "name": "extract_legal_process_info",
    "description": "Extrai informações detalhadas de processos jurídicos.",
    "input_schema": {
      "type": "object",
      "properties": {
        "valorCausa": {
          "type": "string",
          "description": "Se refere ao valor total da causa sugerido na seção que contém os pedidos do autor. Este valor normalmente é sugerido com a seguinte frase ou similar: 'Dá-se à causaRaiz o valor de'",
          "format": "regex",
          "pattern": "^(\\d+).(\\d{2})$"
        },
        "cnj": {
          "type": "string",
          "description": "Se refere ao número do processo"
        },
        "uf": {
          "type": "string",
          "description": "UF do processo"
        },
        "pedidos": {
          "type": "array",
          "description": "Refere-se a TODOS os pedidos exigidos pelo autor que são descritos na seção de pedidos. Se um pedido citar pagamento individual por autor, este array deve conter um item para cada autor. Por exemplo, com a frase 'sugerindo-se o valor de R$ 10.000,00 (dez mil reais) para cada Autor', este array deve conter dois objetos com valor de pedido 10000 e tipo 'Dano Moral'.",
          "items": {
            "type": "object",
            "properties": {
              "tipo": {
                "type": "string",
                "description": "Para cada pedido, se refere ao que está sendo solicitado no processo. Para honorários advocatícios, quando expressos em percentual (ex: 20% sobre valor da causa), deve-se calcular o valor absoluto (ex: para causa de R$ 15.000,00 com honorários de 20%, usar R$ 3.000,00) e preencher no campo valorPedido.",
                "enum": [
                  "Dano Material",
                  "Dano Moral",
                  "Obrigação de fazer"
                ]
              },
              "valorPedido": {
                "type": "string",
                "description": "Corresponde ao valor final designado para o pedido. Para honorários advocatícios percentuais, calcular o valor absoluto (exemplo: honorários de 20% sobre causa de R$ 15.000,00 = R$ 3.000,00). Para valores fixos, usar o valor exato solicitado. Formato obrigatório com 2 casas decimais.",
                "format": "regex",
                "pattern": "^(\\d+).(\\d{2})$"
              }
            }
          }
        },
        "dataDistribuicao": {
          "type": "string",
          "description": "Data e hora que o processo foi oficialmente distribuído pelo cartório, conforme indicado na Anotação de Distribuição. A data normalmente esta no cabeçalho ou rodapé do documento de distribuição, tipicamente após 'JUNTADA DE ANOTAÇÃO DE DISTRIBUIÇÃO'. Converter para formato ISO 8601 (yyyy-MM-dd'T'hh:mm:ss'Z'). Se não houver informação de hora, usar 00:00:00Z."
        },
        "objetos": {
          "type": "object",
          "properties": {
            "objeto": {
              "type": "string",
              "enum": [
                "ATRASO DE VOO",
                "BILHETE/RESERVA",
                "EXTRAVIO DE BAGAGEM",
                "DANOS EM BAGAGEM",
                "CANCELAMENTO DE VOO",
                "REEMBOLSO",
                "OUTROS",
                "OVERBOOKING",
              ],
              "description": "Representa a natureza geral da reclamação ou ação judicial contra a companhia aérea. Selecione a opção que melhor representa o tema central do processo. Importante: enfatize Atraso de vôo como objeto quando houver atraso inicial, mesmo que posteriormente tenha ocorrido cancelamento. Se o voo atrasou primeiro, o objeto deve ser classificado como atraso, independentemente de eventos subsequentes."
            }
          }
        },
        "nomeJuiz": {
          "type": "string",
          "description": "Nome do(a) Juiz(a) responsável pelo processo"
        }
    }
  }
}
]
    text = ''
    text_subs = ''
    text_subs = extract_text_from_pdf(caminho_pdf)

    text = f"""
    <texto_referencia>
    {text_subs}
    </texto_referencia>"""

    generated_text = call_claude(create_request_body(prompt_system=prompt_text, user_text=text, tools =tools_extracao ,tool_name="extract_legal_process_info"))
    result_txt = generated_text[0][0]["input"]

    result_final = result_txt.copy()
    results = {}


    return result_final

def parse_parameter_string(param_string):
    """Converte uma string no formato '<parameter name="key">value' em um dicionário."""
    if not isinstance(param_string, str):
        return param_string  # Retorna como está se não for string
    match = re.match(r'\s*<parameter name="([^"]+)">([^<]*)', param_string.strip())
    if match:
        key, value = match.groups()
        return {key: value.strip()}
    return {}

def parse_pedidos(pedidos_string, valor_pedido):
    """Converte a string de pedidos e valorPedido em uma lista de dicionários."""
    if not isinstance(pedidos_string, str):
        return pedidos_string  # Retorna como está se já for lista
    match = re.match(r'\s*<parameter name="tipo">([^<]*)', pedidos_string.strip())
    if match:
        tipo = match.group(1).strip()
        return [{"tipo": tipo, "valorPedido": str(float(valor_pedido))}]
    return []

def processar_json(result_claude):
    """Processa um arquivo JSON e retorna os dados no formato solicitado."""
    try:
        dados = result_claude
        
        # Extrai os campos 
        cnj = dados.get('cnj', '')
        uf = dados.get('uf', {})
        tribunal = ""
        if uf == "MG":
            tribunal = "Poder Judiciário do Estado de Minas Gerais"
        elif uf == "SP":
            tribunal = "Tribunal de Justiça do Estado de São Paulo"
        elif uf == "BA":
            tribunal = "Tribunal de Justiça do Estado da Bahia"
        elif uf == "RJ":
            tribunal = "Tribunal de Justiça do Estado do Rio de Janeiro"
        nome_juiz = dados.get('nomeJuiz', '')
        data_distribuicao = dados.get('dataDistribuicao', '')
        objetos = dados.get('objetos', {})
        if isinstance(objetos, str):
            objetos = parse_parameter_string(objetos)
        objeto = objetos.get('objeto', '')
        valor_causa = dados.get('valorCausa', '')
        
        # Processa os pedidos
        pedidos = dados.get('pedidos', [])
        valor_pedido = dados.get('valorPedido', '0.0')
        if isinstance(pedidos, str):
            pedidos = parse_pedidos(pedidos, valor_pedido)
        pedido_dano_moral = 0.0
        pedido_dano_material = 0.0
        pedido_obrigacao_fazer = 'Não'
        
        for pedido in pedidos:
            tipo = pedido.get('tipo', '')
            valor_str = pedido.get('valorPedido', '0.0')
            try:
                valor = float(valor_str) if valor_str.strip() else 0.0
            except ValueError:
                print(f"Erro: 'valorPedido' inválido: {valor_str}")
                valor = 0.0
            if tipo.lower() == 'dano moral':
                pedido_dano_moral += valor
            elif tipo.lower() == 'dano material':
                pedido_dano_material += valor
            elif tipo.lower() == 'obrigação de fazer':
                pedido_obrigacao_fazer = 'Sim'
        
        pedido_dano_moral = f"{pedido_dano_moral:.2f}" if pedido_dano_moral > 0 else '0.00'
        pedido_dano_material = f"{pedido_dano_material:.2f}" if pedido_dano_material > 0 else '0.00'
        
        return {
            'cnj': cnj,
            'tribunal': tribunal,
            'nomeJuiz': nome_juiz,
            'dataDistribuicao': data_distribuicao,
            'objeto': objeto,
            'valorCausa': valor_causa,
            'pedidoDanoMoral': pedido_dano_moral,
            'pedidoDanoMaterial': pedido_dano_material,
            'pedidoObrigacaoFazer': pedido_obrigacao_fazer
        }
    except Exception as e:
        print(f"Erro ao processar: {str(e)}")
        return None
    
# Função para pré-processar os dados do processo

def preprocessar_final(json_final, colunas_treinamento):
    # Criar DataFrame
    df = pd.DataFrame([json_final])
    df.columns = [c.strip() for c in df.columns]



    # juiz e tribunal
    df['juiz_id'] = df.get('nomeJuiz', 'NA').fillna('NA').astype(str)
    df['tribunal_id'] = df['tribunal'].fillna('NA').astype(str)
    df['juiz_idx'], _ = pd.factorize(df['juiz_id'])
    df['tribunal_idx'], _ = pd.factorize(df['tribunal_id'])

    # volume do tribunal (como só há 1 processo, assume valor base = 1)
    df['vol_proc_tribunal'] = 1
    df['vol_proc_tribunal_s'] = df['vol_proc_tribunal']

    # histórico do juiz → como só há um processo, zera
    df['hist_conv_juiz'] = 0.0

    # dummies para objeto
    tipo_dummies = pd.get_dummies(df['objeto'], prefix='tipo')
    df = pd.concat([df, tipo_dummies], axis=1)

    # pedidos → dano moral, material, obrigação de fazer
    df['pedidoDanoMoral'] = pd.to_numeric(df.get('pedidoDanoMoral', 0), errors='coerce').fillna(0)
    df['pedidoDanoMaterial'] = pd.to_numeric(df.get('pedidoDanoMaterial', 0), errors='coerce').fillna(0)
    df['pedidoObrigacaoFazer'] = df.get('pedidoObrigacaoFazer', 'Não').apply(
        lambda x: 1 if str(x).strip().lower() == 'sim' else 0
    )

    # valor da causa → escalado
    df['valorCausa'] = pd.to_numeric(df['valorCausa'], errors='coerce').fillna(0.0)
    df['valorCausa_s'] = np.log1p(df['valorCausa'])

    # tempo de sentença (apenas se já tiver)

    # garantir que todas as features usadas no treino existam (mesmo que =0)
    for col in colunas_treinamento:
        if col not in df.columns:
            df[col] = 0.0


    return df




# =========================================
# Interface Streamlit
# =========================================
st.title("📊 JurisForeCast - Previsão de Condenação")

uploaded_file = st.file_uploader("Faça upload do processo (PDF)", type=["pdf"])

if uploaded_file is not None:
    # ler arquivo
    if uploaded_file.name.endswith(".pdf"):
       result_claude = processar_pdf(uploaded_file)
    else:
        raise("Arquivo não suportado")

    st.subheader("📑 Dados carregados")
    #st.write(df.head())
    json_final = processar_json(result_claude)
    # pré-processar
    colunas_A = modelo_A.model.exog_names  
    colunas_B = modelo_B.model.exog_names  
    colunas_C = modelo_C.model.exog_names 

    colunas_union = list(set(colunas_A) | set(colunas_B) | set(colunas_C))

    df_proc = preprocessar_final(json_final, colunas_union)

    X_A = df_proc[colunas_A].astype(float)
    X_B= df_proc[colunas_B].astype(float)
    X_C = df_proc[colunas_C].astype(float)

    prob = modelo_A.predict(X_A)[0]
    prob = float(prob) if np.isfinite(prob) else 0.0
    prob = max(min(prob, 1.0), 0.0)  # limitar entre 0 e 1
    valor_previsto = None
    if prob > 0.5:  # só prever se há chance razoável de condenação
        log_val = modelo_B.predict(X_B)[0]
        if np.isfinite(log_val):
            valor_previsto = np.exp(log_val)
            if valor_previsto < 1 or valor_previsto > 1e7:  # limitar faixa razoável
                valor_previsto = None
    log_tempo = modelo_C.predict(X_C)[0]
    tempo_previsto = np.exp(log_tempo) if np.isfinite(log_tempo) else None
    if tempo_previsto is not None:
        tempo_previsto = int(min(max(tempo_previsto, 30), 2000))  # limitar entre 1 mês e 5 anos
    valor_texto = ""
    tempo_texto = ""


    if not valor_previsto:
        valor_texto = "Indisponível"
    else:
        valor_texto = f"R$ {valor_previsto:,.2f}"

    if not np.isfinite(tempo_previsto) or tempo_previsto <= 0:
        tempo_previsto = np.nan

    if np.isnan(tempo_previsto):
        tempo_texto = "Indisponível"
    else:
        tempo_texto = f"{int(tempo_previsto)} dias"


    # Mostrar resultados
    st.subheader("📈 Resultados Previstos")
    st.metric("Probabilidade de condenação", f"{prob*100:.2f}%")
    st.metric("Valor provável da condenação", valor_texto)
    st.metric("Tempo até sentença provável", f"{int(tempo_previsto)} dias")
