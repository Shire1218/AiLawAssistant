@echo off
chcp 65001 >nul
echo ============================================
echo   劳动法 RAG 法律咨询系统 - 一键启动
echo ============================================
echo.

REM 检查数据文件
if not exist "data\laws_structured.json" (
    echo [1/4] 数据处理中...
    python scripts\parse_laws.py
    python scripts\parse_cases.py
) else (
    echo [1/4] 数据已就绪
)

REM 检查向量索引
if not exist "data\law_knowledge_vector_store.pkl" (
    echo [2/4] 构建向量索引...
    python scripts\build_index.py
) else (
    echo [2/4] 向量索引已就绪
)

REM 检查依赖
echo [3/4] 检查 Python 依赖...
pip install -r backend\requirements.txt -q 2>nul

REM 启动后端
echo [4/4] 启动后端服务...
echo.
echo ============================================
echo   请在浏览器中打开: http://localhost:5000/
echo   (不要直接双击 index.html，通过 Flask 访问可避免跨域问题)
echo ============================================
echo.
python backend\app.py
pause
