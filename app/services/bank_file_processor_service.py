import os
import tempfile
import pandas as pd
import unicodedata
import re
from typing import Tuple, Optional
from fastapi import UploadFile, HTTPException, status


UMBRAL_SOBRANTE = 9.00  # dólares SOBRANTE DE UNA CUOTA Y NO SE GENERE UNA NUEVA


def normalizar_nombre_cliente(nombre: str) -> str:
    """Normaliza el nombre del cliente: mayúsculas, sin tildes, sin comas, sin puntos, sin caracteres especiales excepto ñ."""
    if not nombre:
        return ""
    
    # Convertir a mayúsculas
    nombre = nombre.upper()
    
    # Normalizar unicode (NFD separa caracteres base de diacríticos)
    nombre = unicodedata.normalize('NFD', nombre)
    
    # Eliminar tildes y diacríticos, pero mantener la ñ
    resultado = []
    for char in nombre:
        # Si es una ñ (mayúscula o minúscula), mantenerla
        if char in ['Ñ', 'ñ']:
            resultado.append('Ñ')
        # Si es un carácter base (sin diacrítico), mantenerlo
        elif unicodedata.category(char) != 'Mn':  # Mn = Mark, nonspacing (diacríticos)
            resultado.append(char)
    
    nombre = ''.join(resultado)
    
    # Eliminar comas, puntos y guiones
    nombre = nombre.replace(',', ' ').replace('.', ' ').replace('-', ' ')
    
    # Eliminar caracteres especiales, mantener solo letras, números, espacios y ñ
    nombre = re.sub(r'[^A-Z0-9\sÑ]', '', nombre)
    
    # Limpiar espacios múltiples
    nombre = ' '.join(nombre.split())
    
    return nombre


def debe_sumarse_al_anterior(restante: float, umbral: float = UMBRAL_SOBRANTE) -> bool:
    """Determina si el resto debe sumarse a la cuota anterior."""
    return restante > 0 and restante <= umbral


def agrupar_en_montos(cuotas: list, max_grupo: int = 30000) -> list:
    """Agrupa cuotas en montos hasta un máximo (para Pichincha)."""
    agrupadas = []
    grupo_actual = []
    acumulado = 0
    
    for cuota in cuotas:
        if acumulado + cuota <= max_grupo:
            grupo_actual.append(cuota)
            acumulado += cuota
        else:
            agrupadas.append(grupo_actual)
            grupo_actual = [cuota]
            acumulado = cuota
    
    if grupo_actual:
        agrupadas.append(grupo_actual)
    
    return [sum(g) for g in agrupadas]


def obtener_cuotas_libres(cantidad: int) -> int:
    """Obtiene el número de cuotas libres según la cantidad (para Pichincha)."""
    if cantidad >= 18:
        return 3
    elif 12 <= cantidad < 18:
        return 3
    elif 8 <= cantidad < 12:
        return 3
    elif 4 <= cantidad < 8:
        return 2
    elif cantidad == 3:
        return 1
    else:
        return 0


def extraer_monto_pacifico(linea: str) -> float:
    """Extrae el monto de una línea de formato Pacífico."""
    posible_monto = linea[26:31]
    if posible_monto[:1] == "0":
        monto = int(linea[27:31]) / 100
    else:
        monto = int(posible_monto) / 100
    return monto


def dividir_en_cuotas_pacifico(monto_total: float, linea_original: str, cuota_base: float) -> list:
    """Divide un monto en cuotas para formato Pacífico."""
    cuotas = []
    cantidad_cuotas = int(monto_total // cuota_base)
    restante = round(monto_total - (cantidad_cuotas * cuota_base), 2)
    
    # Generar cuotas "completas"
    for _ in range(cantidad_cuotas):
        monto_txt = f"{int(cuota_base * 100):05d}"
        nueva_linea = linea_original[:26] + monto_txt + linea_original[31:]
        cuotas.append(nueva_linea)
    
    if restante > 0:
        if debe_sumarse_al_anterior(restante) and len(cuotas) > 0:
            # Sumar el sobrante a la ÚLTIMA cuota ya creada
            ultima = cuotas[-1]
            monto_cents = int(ultima[26:31])  # ya viene en centavos
            nuevo_monto_cents = monto_cents + int(round(restante * 100))
            nuevo_monto_txt = f"{nuevo_monto_cents:05d}"
            cuotas[-1] = ultima[:26] + nuevo_monto_txt + ultima[31:]
        else:
            # Crear una cuota aparte con el sobrante
            monto_txt = f"{int(round(restante * 100)):05d}"
            nueva_linea = linea_original[:26] + monto_txt + linea_original[31:]
            cuotas.append(nueva_linea)
    
    return cuotas


class BankFileProcessorService:
    """Servicio para procesar archivos bancarios y dividir cuotas."""
    
    @staticmethod
    async def procesar_archivo(
        archivo: UploadFile,
        banco: str,
        cuota: Optional[float] = None,
        agrupar_hasta: Optional[int] = None
    ) -> Tuple[bytes, str]:
        """
        Procesa un archivo bancario según el banco especificado.
        
        Args:
            archivo: Archivo a procesar
            banco: Tipo de banco (Pacífico, Internacional, BanEcuador, Guayaquil, Pichincha, etc.)
            cuota: Valor de cada cuota (requerido para algunos bancos)
            agrupar_hasta: Monto máximo para agrupar (requerido para Pichincha)
            
        Returns:
            Tuple con el contenido del archivo procesado y el nombre del archivo de salida
        """
        # Validar parámetros según el banco
        if banco == "Pacífico - Interbancario":
            if cuota is None or cuota <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de cuota válido para Pacífico Interbancario"
                )
        if banco in ["Pacífico", "Pacífico-Todo", "Pacífico sin Pichincha"]:
            if cuota is None or cuota <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de cuota válido para bancos Pacífico"
                )
        
        if banco in ["Internacional", "Internacional-Todo"]:
            if cuota is None or cuota <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de cuota válido para bancos Internacional"
                )
        
        if banco in ["BanEcuador", "BanEcuador-Todo"]:
            if cuota is None or cuota <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de cuota válido para BanEcuador"
                )
        
        if banco in ["Guayaquil", "Guayaquil-Todo"]:
            if cuota is None or cuota <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de cuota válido para Guayaquil"
                )
        
        if banco == "Pichincha":
            if agrupar_hasta is None or agrupar_hasta <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Se requiere un valor de agrupación válido para Pichincha"
                )
        
        # Leer contenido del archivo
        contenido = await archivo.read()
        
        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp_input:
            tmp_input.write(contenido)
            tmp_input_path = tmp_input.name
        
        try:
            # Procesar según el banco
            if banco == "Pichincha":
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_pichincha(
                    tmp_input_path, agrupar_hasta * 100
                )
            elif banco == "Pichincha-1C":
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_pichincha_1c(
                    tmp_input_path
                )
            elif banco == "Pacífico - Interbancario":
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_pacifico_interbancario(
                    tmp_input_path, banco, cuota
                )
            # elif banco in ["Pacífico", "Pacífico-Todo", "Pacífico sin Pichincha"]:
            #     resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_pacifico(
            #         tmp_input_path, banco, cuota
            #     )
            elif banco in ["Internacional", "Internacional-Todo"]:
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_internacional(
                    tmp_input_path, banco, cuota
                )
            elif banco in ["BanEcuador", "BanEcuador-Todo"]:
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_banecuador(
                    tmp_input_path, banco, cuota
                )
            elif banco in ["Guayaquil", "Guayaquil-Todo"]:
                resultado_bytes, nombre_salida = await BankFileProcessorService._procesar_guayaquil(
                    tmp_input_path, banco, cuota
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Banco no soportado: {banco}"
                )
            
            return resultado_bytes, nombre_salida
        finally:
            # Limpiar archivo temporal
            try:
                os.unlink(tmp_input_path)
            except Exception:
                pass
    
    @staticmethod
    def _formatear_fila_pichincha(fila: pd.Series) -> str:
        """
        Formatea una fila según el nuevo formato de Pichincha.
        
        Formato esperado (basado en el ejemplo del usuario):
        CO	(vacío)	CUENTA EMPRESA	(vacío)	SECUENCIA	(vacío)	CODIGO CLIENTE	(vacío)	CEDULA/RUC/PAS	(vacío)	MONEDA	VALOR	CUENTA	(vacío)	CODIGO BANCO	(vacío)	AHO/CTE	(vacío)	CUENTA CLIENTE	(vacío)	C/P/R	(vacío)	CEDULA	NOMBRE Y APELLIDOS	DIRECCION	CANTON	TELEFONO	MATRIS EMPRESA	(vacío)	NUM FC / NV	FAC / NV + NUMERO FAC	NUM FC / NV	(varios vacíos)
        
        Ejemplo:
        CO			2100215153		2		6834			0802733956		USD	8100	CTA		10		AHO		2204352893		C		0802733956	A—APA PIANCHICHE ANA GABRIELA	UE BATALLA TARQUI- GUAYACANA-MALIMPIA-QUININDE/ COMUNIDAD GUAYACANA	QUININDE	0994506264	QUITO			001-003-000000952	FAC 001-003-000000952 4/15	001-003-000000952												
        """
        def safe_get(idx: int, default: str = "") -> str:
            """Obtiene un valor del DataFrame de forma segura."""
            if idx < len(fila):
                val = str(fila.iloc[idx]) if pd.notna(fila.iloc[idx]) else ""
                return val.strip() if val else default
            return default
        
        # Construir la fila según el nuevo formato exacto
        # Respetando los campos vacíos entre valores según el ejemplo
        
        campos = []
        
        # 0: CO (siempre "CO")
        campos.append("CO")
        
        # 1: (vacío) - campo vacío después de CO
        campos.append("")
        
        # 2: CUENTA EMPRESA (ejemplo: 2100215153) - columna 1 del archivo original
        campos.append(safe_get(1))
        
        # 3: (vacío) - campo vacío después de CUENTA EMPRESA
        campos.append("")
        
        # 4: SECUENCIA (ejemplo: 2) - columna 2 del archivo original
        campos.append(safe_get(2))
        
        # 5: (vacío) - campo vacío después de SECUENCIA
        campos.append("")
        
        # 6: CODIGO CLIENTE (ejemplo: 6834) - columna 3 del archivo original
        campos.append(safe_get(3))
        
        # 7: (vacío) - campo vacío después de CODIGO CLIENTE
        campos.append("")
        
        # 8: CEDULA / RUC /PAS (ejemplo: 0802733956) - columna 4 del archivo original
        campos.append(safe_get(4))
        
        # 9: (vacío) - campo vacío después de CEDULA/RUC/PAS
        campos.append("")
        
        # 10: MONEDA (ejemplo: USD) - columna 5 del archivo original
        campos.append(safe_get(5))
        
        # 11: VALOR (ejemplo: 8100) - columna 6 del archivo original (este se modifica durante el procesamiento)
        campos.append(safe_get(6))
        
        # 12: CUENTA (ejemplo: CTA) - columna 7 del archivo original
        campos.append(safe_get(7))
        
        # 13: (vacío) - campo vacío después de CUENTA
        campos.append("")
        
        # 14: CODIGO BANCO (ejemplo: 10) - columna 8 del archivo original
        campos.append(safe_get(8))
        
        # 15: (vacío) - campo vacío después de CODIGO BANCO
        campos.append("")
        
        # 16: AHO/CTE (ejemplo: AHO) - columna 9 del archivo original
        campos.append(safe_get(9))
        
        # 17: (vacío) - campo vacío después de AHO/CTE
        campos.append("")
        
        # 18: CUENTA CLIENTE (ejemplo: 2204352893) - columna 10 del archivo original
        campos.append(safe_get(10))
        
        # 19: (vacío) - campo vacío después de CUENTA CLIENTE
        campos.append("")
        
        # 20: C/P/R (ejemplo: C) - columna 11 del archivo original
        campos.append(safe_get(11))
        
        # 21: (vacío) - campo vacío después de C/P/R
        campos.append("")
        
        # 22: CEDULA (ejemplo: 0802733956) - columna 12 del archivo original
        campos.append(safe_get(12))
        
        # 23: NOMBRE Y APELLIDOS (ejemplo: A—APA PIANCHICHE ANA GABRIELA) - columna 13 del archivo original
        campos.append(safe_get(13))
        
        # 24: DIRECCION (ejemplo: UE BATALLA TARQUI- GUAYACANA-MALIMPIA-QUININDE/ COMUNIDAD GUAYACANA) - columna 14 del archivo original
        campos.append(safe_get(14))
        
        # 25: CANTON (ejemplo: QUININDE) - columna 15 del archivo original (normalizar a mayúsculas)
        campos.append(normalizar_nombre_cliente(safe_get(15)))
        
        # 26: TELEFONO (ejemplo: 0994506264) - columna 16 del archivo original
        campos.append(safe_get(16))
        
        # 27: MATRIS EMPRESA (ejemplo: QUITO) - columna 17 del archivo original
        campos.append(safe_get(17))
        
        # 28: (vacío) - campo vacío después de MATRIS EMPRESA
        campos.append("")
        
        # 29: NUM FC / NV (ejemplo: 001-003-000000952) - columna 18 del archivo original
        campos.append(safe_get(18))
        
        # 30: FAC / NV + NUMERO FAC (ejemplo: FAC 001-003-000000952 4/15) - columna 19 del archivo original
        campos.append(safe_get(19))
        
        # 31: NUM FC / NV (ejemplo: 001-003-000000952) - columna 20 del archivo original
        campos.append(safe_get(20))
        
        # Campos vacíos adicionales al final (mantener posiciones pero vacíos)
        # Según el ejemplo, hay varios campos vacíos al final
        # Agregamos campos vacíos adicionales para mantener el formato completo
        num_campos_adicionales = max(0, 40 - len(campos))
        for _ in range(num_campos_adicionales):
            campos.append("")
        
        # Unir con 6 espacios (respetando espacios vacíos)
        return "      ".join(campos)
    
    @staticmethod
    async def _procesar_pichincha(archivo_path: str, max_grupo: int) -> Tuple[bytes, str]:
        """Procesa archivo de Pichincha."""
        df = pd.read_csv(archivo_path, sep="\t", header=None, encoding="cp1252", skiprows=1, dtype=str)
        df[6] = df[6].astype(int)  # CUOTA
        df[4] = df[4].astype(str)  # CEDULA
        df[18] = df[18].astype(str)  # FAC
        df[13] = df[13].astype(str)  # NOMBRE ORDEN A-Z
        
        resultado_filas = []
        
        for (cedula, factura), grupo in df.groupby([4, 18]):
            grupo = grupo.copy().reset_index(drop=True)
            cantidad = len(grupo)
            libres = obtener_cuotas_libres(cantidad)
            
            if cantidad <= 1:
                for _, fila in grupo.iterrows():
                    resultado_filas.append(fila)
                continue
            
            cuotas_libres = grupo.iloc[-libres:] if libres > 0 else pd.DataFrame()
            cuotas_agrupables = grupo.iloc[:-libres] if libres > 0 else grupo
            
            montos = cuotas_agrupables[6].astype(int).tolist()
            filas = cuotas_agrupables.copy()
            
            if len(montos) == 0:
                for _, fila in cuotas_libres.iterrows():
                    resultado_filas.append(fila)
                continue
            
            montos_agrupados = agrupar_en_montos(montos, max_grupo=max_grupo)
            
            i = 0
            for monto_sumado in montos_agrupados:
                fila = filas.iloc[min(i, len(filas)-1)].copy()
                fila[6] = str(monto_sumado)
                resultado_filas.append(fila)
                i += 1
            
            if libres > 0:
                for _, fila in cuotas_libres.iterrows():
                    resultado_filas.append(fila)
        
        # Ordenar por nombre (columna 13)
        df_resultado = pd.DataFrame(resultado_filas)
        if len(df_resultado) > 0 and 13 in df_resultado.columns:
            df_resultado = df_resultado.sort_values(by=13, ascending=True)
        
        # Crear archivo temporal de salida con el nuevo formato
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            for _, fila in df_resultado.iterrows():
                linea_formateada = BankFileProcessorService._formatear_fila_pichincha(fila)
                tmp_output.write(linea_formateada + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    async def _procesar_pichincha_1c(archivo_path: str) -> Tuple[bytes, str]:
        """Procesa archivo de Pichincha-1C (una sola cuota por cliente)."""
        df = pd.read_csv(archivo_path, sep="\t", header=None, encoding="cp1252", skiprows=1, dtype=str)
        df[4] = df[4].astype(str)
        df[18] = df[18].astype(str)
        
        grupo_1c = df.groupby([4, 18]).filter(lambda x: len(x) == 1)
        grupo_1c = grupo_1c.sort_values(by=13)
        
        # Crear archivo temporal de salida con 6 espacios como separador
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            n_cols_1c = grupo_1c.shape[1]
            for _, row in grupo_1c.iterrows():
                # Construir la línea manualmente con 6 espacios como separador
                valores = []
                for col_idx in range(n_cols_1c):
                    if col_idx in row.index:
                        val = str(row[col_idx]) if pd.notna(row[col_idx]) else ""
                    else:
                        val = ""
                    valores.append(val)
                linea = "      ".join(valores)
                tmp_output.write(linea + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    async def _procesar_pacifico(archivo_path: str, banco: str, cuota: float) -> Tuple[bytes, str]:
        """Procesa archivo de Pacífico."""
        df = pd.read_csv(archivo_path, header=None, encoding="cp1252")
        lineas_validas = df[df[0].str.startswith("1OCPCI")][0]
        
        def clave_monto_cedula(linea: str) -> str:
            monto = linea[26:31]
            cedula = linea[106:117].strip()
            return f"{monto}_{cedula}"
        
        def contiene_pichincha(linea: str) -> bool:
            return "PICHINCHA" in linea.upper()
        
        # Claves y conteos iniciales
        claves = lineas_validas.apply(clave_monto_cedula)
        conteo_claves = claves.value_counts()
        
        # Filtro exclusivo para "Pacífico sin Pichincha"
        if banco == "Pacífico sin Pichincha":
            es_single = claves.map(conteo_claves).eq(1)
            es_pichincha = lineas_validas.apply(contiene_pichincha)
            mascara = ~(es_single & es_pichincha)
            lineas_validas = lineas_validas[mascara].reset_index(drop=True)
            claves = lineas_validas.apply(clave_monto_cedula)
            conteo_claves = claves.value_counts()
        
        resultado = []
        
        for linea in lineas_validas.values:
            if banco == "Pacífico sin Pichincha":
                resultado.append(linea)
                continue
            
            clave = clave_monto_cedula(linea)
            monto = extraer_monto_pacifico(linea)
            
            if banco == "Pacífico-Todo" or conteo_claves.get(clave, 0) > 1:
                cuotas = dividir_en_cuotas_pacifico(monto, linea, cuota)
                resultado.extend(cuotas)
            else:
                resultado.append(linea)
        
        # Crear archivo temporal de salida
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            for linea in resultado:
                tmp_output.write(linea + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    def _normalizar_campo_fijo(texto: str, ancho: int) -> str:
        """Normaliza un texto y lo ajusta a un ancho fijo, rellenando con espacios a la derecha si es necesario."""
        if not texto:
            return " " * ancho
        
        # Normalizar el texto (elimina guiones, tildes, etc.)
        texto_normalizado = normalizar_nombre_cliente(texto)
        
        # Ajustar al ancho: truncar si es muy largo, rellenar con espacios a la derecha si es corto
        if len(texto_normalizado) > ancho:
            return texto_normalizado[:ancho]
        else:
            return texto_normalizado.ljust(ancho)
    
    @staticmethod
    def _normalizar_referencia_estado_cuenta(texto: str, ancho: int) -> str:
        """Normaliza la referencia del estado de cuenta: solo normaliza si es texto (nombre banco), no modifica números."""
        if not texto:
            return " " * ancho
        
        texto_limpio = texto.strip()
        
        # Si el texto contiene principalmente números y guiones, solo eliminar guiones y mantener números
        if re.match(r'^[\d\s-]+$', texto_limpio):
            # Es un número de factura, eliminar guiones y espacios, mantener solo números
            solo_numeros = re.sub(r'[^\d]', '', texto_limpio)
            # Ajustar al ancho rellenando con espacios a la derecha
            if len(solo_numeros) > ancho:
                return solo_numeros[:ancho]
            else:
                return solo_numeros.ljust(ancho)
        else:
            # Es texto (nombre de banco), normalizar completamente
            return BankFileProcessorService._normalizar_campo_fijo(texto, ancho)
    
    @staticmethod
    def _formatear_valor_fijo(valor: float, enteros: int, decimales: int) -> str:
        """Formatea un valor numérico sin punto decimal para formato fijo."""
        # Convertir a centavos o la unidad mínima
        valor_entero = int(round(valor * (10 ** decimales)))
        # Formatear con ceros a la izquierda
        formato = f"{{:0{enteros + decimales}d}}"
        return formato.format(valor_entero)
    
    @staticmethod
    async def _procesar_pacifico_interbancario(archivo_path: str, banco: str, cuota: float) -> Tuple[bytes, str]:
        """Procesa archivo de Pacífico Interbancario manteniendo formato de posición fija."""
        # Leer todas las líneas
        lineas_originales = []
        with open(archivo_path, 'r', encoding='cp1252') as f:
            for linea in f:
                linea = linea.rstrip('\n\r')
                if linea.startswith("1OCPCI"):
                    # Asegurar que la línea tenga exactamente 212 caracteres
                    if len(linea) < 212:
                        linea = linea.ljust(212)
                    elif len(linea) > 212:
                        linea = linea[:212]
                    lineas_originales.append(linea)
        
        if not lineas_originales:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se encontraron líneas válidas en el archivo"
            )
        
        def extraer_monto_interbancario(linea: str) -> float:
            """Extrae el monto de una línea de formato Interbancario (columnas 17-31: 13 enteros + 2 decimales)."""
            valor_str = linea[16:31]  # Columnas 17-31 (0-indexed: 16-31)
            if valor_str.strip():
                # Son 13 enteros + 2 decimales sin punto
                valor_centavos = int(valor_str)
                return valor_centavos / 100.0
            return 0.0
        
        def clave_monto_cedula_interbancario(linea: str) -> str:
            """Genera clave única basada en monto y cédula para formato Interbancario."""
            monto = linea[16:31]  # Columnas 17-31
            cedula = linea[106:120].strip()  # Columnas 107-120
            return f"{monto}_{cedula}"
        
        # Contar claves para determinar si hay duplicados
        claves = [clave_monto_cedula_interbancario(linea) for linea in lineas_originales]
        conteo_claves = {}
        for clave in claves:
            conteo_claves[clave] = conteo_claves.get(clave, 0) + 1
        
        resultado = []
        
        for linea in lineas_originales:
            clave = clave_monto_cedula_interbancario(linea)
            monto_total = extraer_monto_interbancario(linea)
            
            # Si hay duplicados o es "Pacífico-Todo", dividir en cuotas
            if conteo_claves.get(clave, 0) > 1:
                cantidad_cuotas = int(monto_total // cuota)
                restante = round(monto_total - (cantidad_cuotas * cuota), 2)
                
                # Generar cuotas completas
                for _ in range(cantidad_cuotas):
                    nueva_linea = list(linea)  # Convertir a lista para modificar
                    
                    # Actualizar valor (columnas 17-31, índice 16-31)
                    nuevo_valor = BankFileProcessorService._formatear_valor_fijo(cuota, 13, 2)
                    for i, char in enumerate(nuevo_valor):
                        if 16 + i < len(nueva_linea):
                            nueva_linea[16 + i] = char
                    
                    # Normalizar referencia estado cuenta (columnas 47-66, índice 46-66)
                    # Puede contener nombre de banco o número de factura
                    referencia_original = linea[46:66].strip()
                    referencia_normalizada = BankFileProcessorService._normalizar_referencia_estado_cuenta(referencia_original, 20)
                    for i, char in enumerate(referencia_normalizada):
                        if 46 + i < len(nueva_linea):
                            nueva_linea[46 + i] = char
                    
                    # Normalizar nombre del cliente (columnas 72-101, índice 71-101)
                    nombre_cliente_original = linea[71:101].strip()
                    nombre_cliente_normalizado = BankFileProcessorService._normalizar_campo_fijo(nombre_cliente_original, 30)
                    for i, char in enumerate(nombre_cliente_normalizado):
                        if 71 + i < len(nueva_linea):
                            nueva_linea[71 + i] = char
                    
                    resultado.append(''.join(nueva_linea))
                
                # Manejar restante
                if restante > 0:
                    if debe_sumarse_al_anterior(restante) and cantidad_cuotas > 0:
                        # Sumar a la última cuota
                        ultima = list(resultado[-1])
                        valor_actual = extraer_monto_interbancario(resultado[-1])
                        nuevo_valor_total = valor_actual + restante
                        nuevo_valor_str = BankFileProcessorService._formatear_valor_fijo(nuevo_valor_total, 13, 2)
                        for i, char in enumerate(nuevo_valor_str):
                            if 16 + i < len(ultima):
                                ultima[16 + i] = char
                        resultado[-1] = ''.join(ultima)
                    else:
                        # Crear cuota adicional
                        nueva_linea = list(linea)
                        nuevo_valor = BankFileProcessorService._formatear_valor_fijo(restante, 13, 2)
                        for i, char in enumerate(nuevo_valor):
                            if 16 + i < len(nueva_linea):
                                nueva_linea[16 + i] = char
                        
                        # Normalizar referencia estado cuenta
                        referencia_original = linea[46:66].strip()
                        referencia_normalizada = BankFileProcessorService._normalizar_referencia_estado_cuenta(referencia_original, 20)
                        for i, char in enumerate(referencia_normalizada):
                            if 46 + i < len(nueva_linea):
                                nueva_linea[46 + i] = char
                        
                        # Normalizar nombre del cliente
                        nombre_cliente_original = linea[71:101].strip()
                        nombre_cliente_normalizado = BankFileProcessorService._normalizar_campo_fijo(nombre_cliente_original, 30)
                        for i, char in enumerate(nombre_cliente_normalizado):
                            if 71 + i < len(nueva_linea):
                                nueva_linea[71 + i] = char
                        
                        resultado.append(''.join(nueva_linea))
            else:
                # No dividir, solo normalizar
                nueva_linea = list(linea)
                
                # Normalizar referencia estado cuenta (columnas 47-66)
                referencia_original = linea[46:66].strip()
                referencia_normalizada = BankFileProcessorService._normalizar_referencia_estado_cuenta(referencia_original, 20)
                for i, char in enumerate(referencia_normalizada):
                    if 46 + i < len(nueva_linea):
                        nueva_linea[46 + i] = char
                
                # Normalizar nombre del cliente (columnas 72-101)
                nombre_cliente_original = linea[71:101].strip()
                nombre_cliente_normalizado = BankFileProcessorService._normalizar_campo_fijo(nombre_cliente_original, 30)
                for i, char in enumerate(nombre_cliente_normalizado):
                    if 71 + i < len(nueva_linea):
                        nueva_linea[71 + i] = char
                
                resultado.append(''.join(nueva_linea))
        
        # Crear archivo temporal de salida
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            for linea in resultado:
                tmp_output.write(linea + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    async def _procesar_internacional(archivo_path: str, banco: str, cuota: float) -> Tuple[bytes, str]:
        """Procesa archivo de Internacional."""
        # Leer línea por línea preservando campos vacíos
        lineas_originales = []
        with open(archivo_path, 'r', encoding='cp1252') as f:
            lineas = f.readlines()
            for i, linea in enumerate(lineas):
                if i == 0:  # Saltar header
                    continue
                linea = linea.rstrip('\n\r')
                if linea.startswith("CO"):
                    campos = linea.split('\t')
                    lineas_originales.append(campos)
        
        if not lineas_originales:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se encontraron líneas válidas en el archivo"
            )
        
        # Determinar número máximo de columnas
        n_cols = max(len(campos) for campos in lineas_originales)
        
        # Normalizar todas las líneas al mismo número de columnas
        lineas_normalizadas = []
        for campos in lineas_originales:
            while len(campos) < n_cols:
                campos.append("")
            lineas_normalizadas.append(campos)
        
        # Crear DataFrame para procesamiento
        df = pd.DataFrame(lineas_normalizadas, dtype=str)
        df_validado = df[df[0] == "CO"].copy()
        
        df_validado["clave"] = df_validado[6].astype(str) + "_" + df_validado[12].astype(str)
        conteo_claves = df_validado["clave"].value_counts()
        
        idx_na = [20, 21, 22, 23, 25, 26]
        nuevas_filas = []
        
        for df_idx, row in df_validado.iterrows():
            clave = row["clave"]
            try:
                monto_total = int(str(row[6]).strip()) / 100 if str(row[6]).strip() else 0
            except:
                continue
            
            # Obtener la línea original correspondiente (df_idx es el índice en el DataFrame original)
            campos_originales = lineas_normalizadas[df_idx].copy()
            
            if banco == "Internacional-Todo" or conteo_claves[clave] > 1:
                cantidad_cuotas = int(monto_total // cuota)
                restante = round(monto_total - (cantidad_cuotas * cuota), 2)
                
                for _ in range(cantidad_cuotas):
                    nueva = campos_originales.copy()
                    nueva[1] = "800638421"  # Valor fijo después de CO
                    nueva[6] = str(int(round(cuota * 100)))
                    # Normalizar nombre (columna 13), dirección (columna 14) y ciudad (columna 17)
                    if 13 < len(nueva):
                        nueva[13] = normalizar_nombre_cliente(nueva[13] if nueva[13] else "")
                    if 14 < len(nueva):
                        nueva[14] = normalizar_nombre_cliente(nueva[14] if nueva[14] else "")
                    if 17 < len(nueva):
                        nueva[17] = normalizar_nombre_cliente(nueva[17] if nueva[17] else "")
                    for idx_na_val in idx_na:
                        if idx_na_val < len(nueva):
                            nueva[idx_na_val] = "NA"
                    nuevas_filas.append(nueva)
                
                if restante > 0:
                    if debe_sumarse_al_anterior(restante) and cantidad_cuotas > 0:
                        ult = nuevas_filas[-1]
                        ult[6] = str(int(ult[6]) + int(round(restante * 100)))
                    else:
                        nueva = campos_originales.copy()
                        nueva[1] = "800638421"  # Valor fijo después de CO
                        nueva[6] = str(int(round(restante * 100)))
                        # Normalizar nombre (columna 13), dirección (columna 14) y ciudad (columna 17)
                        if 13 < len(nueva):
                            nueva[13] = normalizar_nombre_cliente(nueva[13] if nueva[13] else "")
                        if 14 < len(nueva):
                            nueva[14] = normalizar_nombre_cliente(nueva[14] if nueva[14] else "")
                        if 17 < len(nueva):
                            nueva[17] = normalizar_nombre_cliente(nueva[17] if nueva[17] else "")
                        for idx_na_val in idx_na:
                            if idx_na_val < len(nueva):
                                nueva[idx_na_val] = "NA"
                        nuevas_filas.append(nueva)
            else:
                nueva = campos_originales.copy()
                nueva[1] = "800638421"  # Valor fijo después de CO
                # Normalizar nombre (columna 13), dirección (columna 14) y ciudad (columna 17)
                if 13 < len(nueva):
                    nueva[13] = normalizar_nombre_cliente(nueva[13] if nueva[13] else "")
                if 14 < len(nueva):
                    nueva[14] = normalizar_nombre_cliente(nueva[14] if nueva[14] else "")
                if 17 < len(nueva):
                    nueva[17] = normalizar_nombre_cliente(nueva[17] if nueva[17] else "")
                for idx_na_val in idx_na:
                    if idx_na_val < len(nueva):
                        nueva[idx_na_val] = "NA"
                nuevas_filas.append(nueva)
        
        # Asegurar que todas las filas tengan el mismo número de columnas
        for fila in nuevas_filas:
            while len(fila) < n_cols:
                fila.append("")
        
        # Crear archivo temporal de salida con 6 espacios como separador
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            for fila in nuevas_filas:
                # Asegurar que la fila tenga exactamente n_cols elementos
                fila_completa = fila[:n_cols] if len(fila) >= n_cols else fila + [""] * (n_cols - len(fila))
                # Asegurar que columna 1 siempre sea "800638421"
                if len(fila_completa) > 1:
                    fila_completa[1] = "800638421"
                # Unir con 6 espacios
                linea = "      ".join(fila_completa)
                tmp_output.write(linea + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    async def _procesar_banecuador(archivo_path: str, banco: str, cuota: float) -> Tuple[bytes, str]:
        """Procesa archivo de BanEcuador."""
        try:
            df = pd.read_csv(archivo_path, sep="|", header=None, encoding="cp1252")
        except pd.errors.ParserError:
            df = pd.read_csv(archivo_path, sep="|", header=None, encoding="cp1252", skiprows=1, dtype=str)
        
        df_temp = df.copy()
        df_temp["clave"] = df_temp[0].astype(str).str.strip() + "_" + df_temp[6].astype(str).str.strip()
        conteo_claves = df_temp["clave"].value_counts()
        
        nuevas_filas = []
        
        for i, row in df.iterrows():
            clave = df_temp.loc[i, "clave"]
            try:
                monto_total = float(row[0])
            except:
                continue
            
            if banco == "BanEcuador-Todo" or conteo_claves[clave] > 1:
                cantidad_cuotas = int(monto_total // cuota)
                restante = round(monto_total - (cantidad_cuotas * cuota), 2)
                
                for _ in range(cantidad_cuotas):
                    nueva = row.copy()
                    nueva[0] = f"{cuota:.2f}"
                    nuevas_filas.append(nueva.astype(str))
                
                if restante > 0:
                    if debe_sumarse_al_anterior(restante) and cantidad_cuotas > 0:
                        ult = nuevas_filas[-1]
                        nuevo = round(float(ult[0]) + restante, 2)
                        ult[0] = f"{nuevo:.2f}"
                    else:
                        nueva = row.copy()
                        nueva[0] = f"{restante:.2f}"
                        nuevas_filas.append(nueva.astype(str))
            else:
                nuevas_filas.append(row)
        
        df_final = pd.DataFrame(nuevas_filas)
        
        # Normalizar nombre del cliente (columna 5) - convertir a mayúsculas, sin tildes, sin caracteres especiales excepto ñ
        if len(df_final.columns) > 5:
            df_final[5] = df_final[5].astype(str).apply(normalizar_nombre_cliente)
        
        # Crear archivo temporal de salida
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            df_final.to_csv(tmp_output.name, sep="|", index=False, header=False, encoding="cp1252", quoting=3)
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida
    
    @staticmethod
    async def _procesar_guayaquil(archivo_path: str, banco: str, cuota: float) -> Tuple[bytes, str]:
        """Procesa archivo de Guayaquil."""
        with open(archivo_path, "r", encoding="cp1252") as f:
            lineas = f.readlines()[1:]
        
        registros = [linea.strip().split("\t") for linea in lineas if linea.startswith("CO")]
        df = pd.DataFrame(registros)
        
        df_temp = df.copy()
        df_temp["clave"] = df_temp[6].astype(str).str.strip() + "_" + df_temp[12].astype(str).str.strip()
        conteo_claves = df_temp["clave"].value_counts()
        
        nuevas_filas = []
        
        for i, row in df.iterrows():
            clave = df_temp.loc[i, "clave"]
            try:
                monto_total = int(row[6]) / 100
            except:
                continue
            
            if banco == "Guayaquil-Todo" or conteo_claves[clave] > 1:
                cantidad_cuotas = int(monto_total // cuota)
                restante = round(monto_total - (cantidad_cuotas * cuota), 2)
                
                for _ in range(cantidad_cuotas):
                    nueva = row.copy()
                    nueva[6] = str(int(round(cuota * 100)))
                    nuevas_filas.append(nueva)
                
                if restante > 0:
                    if debe_sumarse_al_anterior(restante) and cantidad_cuotas > 0:
                        ult = nuevas_filas[-1]
                        ult[6] = str(int(ult[6]) + int(round(restante * 100)))
                    else:
                        nueva = row.copy()
                        nueva[6] = str(int(round(restante * 100)))
                        nuevas_filas.append(nueva)
            else:
                nuevas_filas.append(row)
        
        df_final = pd.DataFrame(nuevas_filas)
        
        # Crear archivo temporal de salida con 6 espacios como separador
        with tempfile.NamedTemporaryFile(delete=False, mode='w', suffix='.txt', encoding='cp1252') as tmp_output:
            n_cols_guayaquil = df_final.shape[1]
            for _, row in df_final.iterrows():
                # Construir la línea manualmente con 6 espacios como separador
                valores = []
                for col_idx in range(n_cols_guayaquil):
                    if col_idx in row.index:
                        val = str(row[col_idx]) if pd.notna(row[col_idx]) else ""
                    else:
                        val = ""
                    valores.append(val)
                linea = "      ".join(valores)
                tmp_output.write(linea + "\n")
            tmp_output_path = tmp_output.name
        
        # Leer el resultado
        with open(tmp_output_path, 'rb') as f:
            resultado_bytes = f.read()
        
        # Limpiar
        os.unlink(tmp_output_path)
        
        nombre_base = os.path.splitext(os.path.basename(archivo_path))[0]
        nombre_salida = f"{nombre_base}_dividido.txt"
        
        return resultado_bytes, nombre_salida

