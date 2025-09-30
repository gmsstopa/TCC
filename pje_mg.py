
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
import pyautogui
import numpy as np

URL_INICIAL = "https://pje.tjmg.jus.br/pje/Painel/painel_usuario/advogado.seam"

def ler_coluna_xlsx(caminho_arquivo, uf = "MG"):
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
    
    df = pd.read_excel(caminho_arquivo, header=0)

    filtered_df_loc = df.loc[df['UF'] == uf, ['NR_CNJ']]

    lista_valores = filtered_df_loc["NR_CNJ"].unique()

    lista_valores = lista_valores.astype(str)

    lista_valores = np.char.replace(lista_valores, ".8.13.", "")

    lista_valores = np.char.replace(lista_valores, ".", "")

    lista_valores = np.char.replace(lista_valores, "-", "")

    selected = lista_valores[1003:1100]
    
    return selected

def iniciar_driver():
    user_download_dir = os.path.join(os.path.expanduser("~"), "Downloads")

    # Gera nome da pasta com base na data atual
    hoje = datetime.date.today().isoformat() 
    download_folder_name = f"latam_pje_mg_{hoje}"
    download_dir = os.path.join(user_download_dir, download_folder_name)


    # Certifique-se de que a pasta existe
    os.makedirs(download_dir, exist_ok=True)

    # Configurar o Chrome
    options = webdriver.ChromeOptions()
    options.add_extension("/users/anderson/downloads/signer.crx")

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
    print(f"Acessando URL inicial: ")
    driver.get("https://pje.tjmg.jus.br/pje/login.seam")

    # = WebDriverWait(driver, 120).until(
   #     EC.element_to_be_clickable((By.ID, "botaoRedirecionarSSO"))  
    #)
   # aba_button.click()
    
    try:
    # Aguardar até que o DOM esteja completamente carregado
        WebDriverWait(driver, 10).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        print("DOM carregado completamente.")

        # Aguardar o iframe ssoFrame estar presente
        try:
            sso_frame = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "ssoFrame"))
            )
            print("Iframe ssoFrame encontrado.")
            # Mudar o contexto para o iframe
            driver.switch_to.frame(sso_frame)
        except TimeoutException:
            print("Timeout: Iframe ssoFrame não encontrado.")
            raise

        # Verificar se o botão está presente
        try:
            cert_button = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "kc-pje-office"))
            )
            print("Botão kc-pje-office encontrado.")
        except TimeoutException:
            print("Timeout: Botão kc-pje-office não encontrado no iframe.")
            # Capturar o HTML do iframe para depuração
            with open("iframe_page_source.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            print("HTML do iframe salvo em 'iframe_page_source.html' para análise.")
            raise

        # Verificar se o botão está visível e habilitado
        if cert_button.is_displayed() and cert_button.is_enabled():
            print("Botão está visível e habilitado.")
        else:
            print("Botão não está visível ou não está habilitado.")
            raise Exception("Botão não interativo.")

        # Tentar clicar no botão
        
        print("Tentando clique normal...")
        cert_button.click()
        print("Clique normal executado.")

        # Voltar ao contexto principal
        driver.switch_to.default_content()

        # Aguardar um momento para verificar o resultado
        time.sleep(2)
        print("Página após clique:", driver.current_url)

    except Exception as e:
        print(f"Erro: {e}")
        # Capturar o HTML da página para depuração
        with open("page_source.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("HTML da página salvo em 'page_source.html' para análise.")
        

  # --- Início da automação do pop-up de desktop com PyAutoGUI ---

    # 1. Aguarde o pop-up da aplicação Java aparecer.
    # O Selenium não pode 'esperar' por ele, então usamos um tempo de espera fixo.
    # Ajuste o valor se o pLop-up demorar mais para carregar.
    time.sleep(2) 
    #print(pyautogui.position())

    # 2. Localize e clique na área de digitação do pop-up.
    # Você precisará de uma imagem (um screenshot) da caixa de texto onde a senha será digitada.
    # Salve essa imagem em um arquivo .png.å
    screenWidth, screenHeight = pyautogui.size()

    # Calculate center coordinates
    centerX = screenWidth / 2
    centerY = screenHeight / 2

    # Move the mouse to the center of the screen
    pyautogui.moveTo(centerX, centerY)
    pyautogui.click(centerX, centerY)
    time.sleep(2) 

    # 3. Digite a senha
    # O PyAutoGUI simula a digitação no local onde o cursor está.
    pyautogui.write('Lbca2025')
    pyautogui.press('enter')
    # 4. Localize e clique no botão 'OK'.
    # Da mesma forma, você precisará de uma imagem do botão 'OK' do pop-up.


    # --- Fim da automação do pop-up de desktop com PyAutoGUI —

  
    time.sleep(2) 

    acessa_pagina_inicial(driver)

def acessa_pagina_inicial(driver):
    driver.get(URL_INICIAL)
    try:
        proc_button = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.ID, "tabConsultaProcesso_lbl"))  
        )
        proc_button.click() 
    except Exception:
        driver.get(URL_INICIAL)
        proc_button = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.ID, "tabConsultaProcesso_lbl"))  
        )
        proc_button.click() 

    
    time.sleep(5)
 


    
   
   
    


def fluxo_selenium(cnj, driver):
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
    #print("CNJ:", cnj)
    screenWidth, screenHeight = pyautogui.size()
    original_window = driver.current_window_handle


    # Calculate center coordinates
    centerX = screenWidth / 2
    centerY = screenHeight / 2
    try:
         # Check for iframes and switch to the correct one if present
        try:
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            print(f"Found {len(iframes)} iframe(s)")
            for iframe in iframes:
                driver.switch_to.frame(iframe)
                try:
                    # Try locating the input field in this iframe
                    numero_processo_input = WebDriverWait(driver, 15).until(
                        EC.visibility_of_element_located((By.ID, "fPP:numeroProcesso:numeroSequencial"))
                    )
                    print("Input field found in iframe")
                    break  # Exit loop if input field is found
                except TimeoutException:
                    print("Input field not found in this iframe, switching back")
                    driver.switch_to.default_content()
        except NoSuchElementException:
            print("No iframes found, continuing in main content")

        # Wait for the input field to be visible
        try:
            numero_processo_input = WebDriverWait(driver, 15).until(
                EC.visibility_of_element_located((By.ID, "fPP:numeroProcesso:numeroSequencial"))
            )
            print("Input field located successfully")
            
            # Clear the input field and send the process number
            numero_processo_input.clear()
            numero_processo_input.send_keys(cnj)  # Replace with actual process number
        except TimeoutException:
            print("Timeout: Could not locate input field with ID 'fPP:numeroProcesso:numeroSequencial'")
            raise

        # Wait for the search button to be clickable
        try:
            search_button = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.ID, "fPP:searchProcessos"))
            )
            print("Search button located successfully")
            search_button.click()
        except TimeoutException:
            print("Timeout: Could not locate search button with ID 'fPP:searchProcessos'")
            # Fallback: Try locating the button using XPath (adjust XPath as needed)
        

        # Optional: Add a delay to observe the result
        time.sleep(2)

        driver.switch_to.default_content()
        print("Switched back to default content for scrolling")

    # Try scrolling to the top of the main window
        try:
            driver.execute_script("window.scrollTo({ top: 0, behavior: 'smooth' });")
            print("Attempted to scroll main window to top")
            
            # Verify scroll position
            scroll_position = driver.execute_script("return window.pageYOffset;")
            print(f"Current scroll position: {scroll_position}")
            if scroll_position == 0:
                print("Successfully scrolled to the top of the main window")
            else:
                print("Main window scroll did not reach top")
        except Exception as e:
            print(f"Failed to scroll main window: {e}")

        iframe = WebDriverWait(driver, 120).until(
            EC.presence_of_element_located((By.ID, "frameConsultaProcessos"))
        )
        driver.switch_to.frame(iframe)

        WebDriverWait(driver, 120).until(
            EC.presence_of_element_located((By.ID, "fPP:processosTable:tb"))
        )
        link = WebDriverWait(driver, 120).until(
            EC.element_to_be_clickable((By.XPATH, "//tbody[@id='fPP:processosTable:tb']//tr[1]/td[2]//a[@class='btn-link btn-condensed']"))
        )
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", link)    
        link.click()

        time.sleep(5)
        all_windows = driver.window_handles
        second_window = [w for w in all_windows if w != original_window][-1]

        driver.switch_to.window(second_window)

        pyautogui.click(centerX, centerY)

        print("Aguardando página de detalhes...")
 
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "navbar"))
        )
        print("Página de detalhes carregada.")

        # Localizar e clicar no botão de dropdown de download
        print("Localizando o botão de dropdown de download...")
        download_dropdown = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//li[contains(@class, 'filtros-download')]//a[contains(@class, 'dropdown-toggle')]//i[contains(@class, 'fa-download')]"))
        )
        print("Botão de dropdown encontrado.")

        # Rolar até o botão e clicar para abrir o dropdown
        print("Rolando até o botão de dropdown...")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", download_dropdown)
        try:
            download_dropdown.click()
            print("Dropdown aberto com sucesso.")
        except ElementClickInterceptedException:
            print("Clique no dropdown interceptado. Tentando via JavaScript...")
            driver.execute_script("arguments[0].click();", download_dropdown)
            print("Dropdown aberto via JavaScript.")

        # Aguardar o dropdown estar visível
        print("Aguardando o menu dropdown estar visível...")
        WebDriverWait(driver, 50).until(
            EC.visibility_of_element_located((By.XPATH, "//li[contains(@class, 'filtros-download')]//div[contains(@class, 'dropdown-menu')]"))
        )
        print("Menu dropdown visível.")

        # Localizar o botão de download genérico (visível, type="button", dentro do dropdown)
        print("Localizando o botão de download...")
        download_button = WebDriverWait(driver, 50).until(
            EC.element_to_be_clickable((
                By.XPATH, 
                "//div[contains(@class, 'dropdown-menu')]//input[@type='button' and @value='Download' and contains(@class, 'btn btn-primary') and not(contains(@style, 'display: none'))]"
            ))
        )
        print("Botão de download encontrado:", download_button.get_attribute("id"))

        # Verificar se o botão está visível e habilitado
        if download_button.is_displayed() and download_button.is_enabled():
            print("Botão de download está visível e habilitado.")
        else:
            raise Exception("Botão de download não está visível ou habilitado.")

        # Rolar até o botão e clicar
        print("Rolando até o botão de download...")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", download_button)
        try:
            download_button.click()
            print("Botão de download clicado com sucesso.")
        except ElementClickInterceptedException:
            print("Clique no botão de download interceptado. Tentando via JavaScript...")
            driver.execute_script("arguments[0].click();", download_button)
            print("Botão de download clicado via JavaScript.")

        # Aguardar a conclusão da chamada AJAX (verificar se o botão oculto existe)
#print("Aguardando a conclusão da chamada AJAX...")
       # WebDriverWait(driver, 10).until(
#EC.presence_of_element_located((By.ID, "navbar:downloadProcesso"))
        #)
        #("Botão oculto navbar:downloadProcesso encontrado.")

        # Verificar se o download foi iniciado (aguardar brevemente)
        #.sleep(5)
        print("URL após clique:", driver.current_url)

      
        print("Download iniciado.")
        time.sleep(50)

        all_windows = driver.window_handles
        for handle in all_windows:
            if handle != original_window:
                driver.switch_to.window(handle)
                driver.close()

        driver.switch_to.window(original_window)
#all_windows[1] = None
        acessa_pagina_inicial(driver)

        # Se ainda existe a aba do processo, fecha ela
       # if second_window in all_windows:
#driver.switch_to.window(second_window)
         #   driver.close()
        #    print("Aba do processo fechada.")

        # Garante que voltou pra original



    except NoSuchElementException as e:
        print(f"Elemento não encontrado: {e}")
    except Exception as e:
        print(f"Erro ao processar a página: {e}")
        print(traceback.format_exc())


if __name__ == "__main__":
    lista_cnjs = ler_coluna_xlsx("Levantamento Latam 10.04.2025.xlsx")
    driver = iniciar_driver()
    autenticar_com_certificado(driver)
    for cnj in lista_cnjs:
        fluxo_selenium(cnj,driver)
    driver.quit()


