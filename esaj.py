
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException
import urllib.parse
import time
import traceback
import datetime
import os

def ler_coluna_xlsx(caminho_arquivo):
    """
    Lê uma planilha de processos em Excel (.xlsx) e retorna os valores únicos da coluna de CNJs.

    Parâmetros:
    -----------
    caminho_arquivo : str
        Caminho para o arquivo .xlsx que será lido.

    Retorno:
    --------
    numpy.ndarray
        Um array contendo os valores únicos encontrados na quinta coluna (índice 4) da planilha - referente aos CNJs.

    """
    
    df = pd.read_excel(caminho_arquivo, header=None,skiprows=[0])
    lista_valores = df[4].unique()
    
    return lista_valores

def iniciar_driver():
    user_download_dir = os.path.join(os.path.expanduser("~"), "Downloads")

    # Gera nome da pasta com base na data atual
    hoje = datetime.date.today().isoformat() 
    download_folder_name = f"latam_esaj_{hoje}"
    download_dir = os.path.join(user_download_dir, download_folder_name)


    # Certifique-se de que a pasta existe
    os.makedirs(download_dir, exist_ok=True)

    # Configurar o Chrome
    options = webdriver.ChromeOptions()
    options.add_extension("/users/gabrielstopa/downloads/signer.crx")

    # Define as preferências
    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True  
    }
    options.add_experimental_option("prefs", prefs)

    # Inicializar o driver com as opções
    driver = webdriver.Chrome(options=options)
    return driver

def autenticar_com_certificado(driver):
    url_inicial = "https://esaj.tjsp.jus.br/esaj/identificacao.do?retorno=https%3A//esaj.tjsp.jus.br/cpopg/show.do%3Fprocesso.codigo%3D2S001N95G0000%26processo.foro%3D100%26processo.numero%3D1144193-19.2022.8.26.0100"
    print(f"Acessando URL inicial: {url_inicial}")
    driver.get(url_inicial)

    aba_button = WebDriverWait(driver, 120).until(
        EC.element_to_be_clickable((By.ID, "linkAbaCertificado"))  
    )
    aba_button.click()

    entrar_button = WebDriverWait(driver, 120).until(
        EC.element_to_be_clickable((By.ID, "submitCertificado"))  
    )
    entrar_button.click()

    # Tempo para autorizar manualmente a extensão
    time.sleep(15)


def fluxo_selenium(url, params, driver):
    """
    Executa um fluxo automatizado para acessar a página do ESAJ e baixar documentos usando Selenium.

    Este fluxo realiza os seguintes passos:
    1. Constrói a URL com parâmetros fornecidos.
    2. Abre a URL no navegador Chrome usando Selenium.
    3. Clica nos botões de "Visualizar autos", "Selecionar todos", "Salvar", "Continuar" e "Baixar documento", nessa ordem.
    4. Fecha o navegador ao final da execução, mesmo em caso de erro.

    Parâmetros:
    -----------
    url : str
        A URL base da aplicação web a ser acessada.
    
    params : dict
        Um dicionário contendo os parâmetros da query string a serem anexados à URL.

    driver: obj
        O driver do Chrome a ser utilizado na execução.
    """
    

    try:
        query_string = urllib.parse.urlencode(params)
        full_url = f"{url}?{query_string}"
        # 1. Acessar a URL com os parâmetros
        print(f"Acessando: {full_url}")
        driver.get(full_url)

        # 2. Tenta encontrar o botão de visualizar autos. Caso não encontre, pula a execução
        for tentativa in range(1, 3):
            try:
                if (len(driver.window_handles) < 2):
                    print(f"Tentativa {tentativa} de clique no botão 'linkPasta'...")
                    # Espera até que o botão seja clicável
                    initial_button = WebDriverWait(driver, 60).until(
                        EC.element_to_be_clickable((By.ID, "linkPasta"))
                    )
                    initial_button.click()
                    time.sleep(3)  
                    
                    if "múltiplas consultas instantâneas" in driver.page_source.lower():
                        print("Mensagem de bloqueio detectada. Aguardando e tentando novamente...")
                        time.sleep(10)
                    else:
                        print("Clique realizado com sucesso.")

            except TimeoutException:
                    print("Botão 'linkPasta' não encontrado ou não clicável.")
                    return
            except ElementClickInterceptedException:
                    print("O botão foi interceptado por outro elemento. Aguardando e tentando novamente...")
                    time.sleep(2)


        time.sleep(5)

        driver.switch_to.window(driver.window_handles[1])
        ## 3. Clicar no botão de selecionar todos
        result = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.ID, "selecionarButton"))  
        )
        result.click()

        # 4. Clicar no botão de salvar
        salvar = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.ID, "salvarButton"))  
        )
        salvar.click()

        # 5. Clicar no botão de continuar

        opcao = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.ID, "opcao1")) 
        )
        opcao.click()

        opcao2 = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.ID, "opcao2")) 
        )
        opcao2.click()
        opcao.click()

        continuar = WebDriverWait(driver, 30).until(
                    EC.element_to_be_clickable((By.ID, "botaoContinuar")) 
        )

        driver.execute_script("arguments[0].focus();", continuar)
        time.sleep(0.2)
        continuar.click()

        time.sleep(5)
        # 6. Clicar no botão de baixar
        baixar = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.ID, "btnDownloadDocumento"))  
        )
        baixar.click()

        time.sleep(10)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])


    except NoSuchElementException as e:
        print(f"Elemento não encontrado: {e}")
    except Exception as e:
        print(f"Erro ao processar a página: {e}")
        print(traceback.format_exc())


if __name__ == "__main__":
    lista_cnjs = ler_coluna_xlsx("/users/gabrielstopa/downloads/Levantamento Latam 10.04.2025.xlsx")
    driver = iniciar_driver()
    autenticar_com_certificado(driver)
    for cnj in lista_cnjs:
        url = "https://esaj.tjsp.jus.br/cpopg/search.do;"
        params = {
        "cbPesquisa": "NUMPROC",
        "numeroDigitoAnoUnificado": "",
        "foroNumeroUnificado": "",
        "dadosConsulta.valorConsultaNuUnificado": "",
        "dadosConsulta.tipoNuProcesso": "UNIFICADO",
        }

        partes = cnj.split(".")

        parte1 = f"{partes[0]}.{partes[1]}"  
        parte2 = partes[-1]                  
        
        params["dadosConsulta.valorConsultaNuUnificado"] = cnj
        params["numeroDigitoAnoUnificado"] = parte1
        params["foroNumeroUnificado"] = parte2
        fluxo_selenium(url,params,driver)
    driver.quit()


