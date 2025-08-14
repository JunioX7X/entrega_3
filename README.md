# Generador de Hechos y Consultas Prolog de la NFL (2009-2018)

Este proyecto procesa el dataset **"NFL Play by Play 2009-2018 (v5).csv"** y genera dos archivos en formato Prolog:

- **nfl_facts.pl** → Contiene los hechos de partidos, jugadas de anotación y puntuaciones finales.
- **nfl_queries.pl** → Contiene consultas listas para ejecutarse en SWI-Prolog.

## 📦 Requisitos

- Python 3.8 o superior
- Paquetes listados en `requirements.txt`
- [SWI-Prolog](https://www.swi-prolog.org/Download.html) para ejecutar las consultas

## 📂 Estructura del Proyecto

├── NFL Play by Play 2009-2018 (v5).csv # Dataset original (no incluido)
├── main.py # Script principal
├── nfl_facts.pl # Hechos generados
├── nfl_queries.pl # Consultas generadas
├── requirements.txt
└── README.md



## 🚀 Instalación y Uso

### 1️⃣ Clonar el repositorio o copiar los archivos
```bash
git clone <URL_REPOSITORIO>
cd <CARPETA_PROYECTO>



2️⃣ Instalar dependencias de Python
pip install -r requirements.txt



3️⃣ Colocar el dataset

Asegúrate de tener el archivo CSV NFL Play by Play 2009-2018 (v5).csv en la carpeta raíz del proyecto.
Puedes descargarlo desde Kaggle o la fuente original.

4️⃣ Ejecutar el script

python main.py


python main.py --season 2015 --file "NFL Play by Play 2009-2018 (v5).csv"


Abrir terminal en la carpeta del proyecto

Iniciar Prolog:

swipl


Cargar archivos generados:

?- ['nfl_facts.pl', 'nfl_queries.pl'].


Ejecutar ejemplos de consultas:

?- equipos_ganadores.
?- ganaron_por_mas_de(10).
?- partidos_con_anotacion(pass).
?- partidos_con_multiples_field_goals.
?- partidos_con_safety.
?- ganadores_en_fecha('2015-09-13').
