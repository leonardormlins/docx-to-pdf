import os
import tempfile
import logging
import time
from pathlib import Path
from typing import Optional
import subprocess
import shutil

from fastapi import FastAPI, File, UploadFile, HTTPException, Response
from fastapi.responses import StreamingResponse
import uvicorn

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="DOCX to PDF Converter", version="1.0.0")

# Configurações
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
CONVERSION_TIMEOUT = 90  # 90 segundos
ALLOWED_EXTENSIONS = {'.docx'}
ALLOWED_MIME_TYPES = {'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}

def sanitize_filename(filename: str) -> str:
    """Sanitiza o nome do arquivo para evitar path traversal"""
    return Path(filename).name

def validate_file(file: UploadFile) -> None:
    """Valida o arquivo recebido"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Nome do arquivo é obrigatório")
    
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400, 
            detail=f"Extensão não suportada. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Tipo MIME não suportado"
        )

def convert_docx_to_pdf(input_path: Path, output_dir: Path) -> Path:
    """Converte DOCX para PDF usando LibreOffice headless"""
    try:
        cmd = [
            'libreoffice',
            '--headless',
            '--nologo',
            '--nodefault',
            '--nofirststartwizard',
            '--convert-to', 'pdf',
            '--outdir', str(output_dir),
            str(input_path)
        ]
        
        logger.info(f"Executando comando: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=CONVERSION_TIMEOUT
        )
        
        if result.returncode != 0:
            logger.error(f"LibreOffice falhou: {result.stderr}")
            raise RuntimeError(f"Falha na conversão: {result.stderr}")
        
        # LibreOffice gera o PDF com o mesmo nome mas extensão .pdf
        pdf_name = input_path.stem + '.pdf'
        pdf_path = output_dir / pdf_name
        
        if not pdf_path.exists():
            raise RuntimeError("Arquivo PDF não foi gerado")
        
        return pdf_path
        
    except subprocess.TimeoutExpired:
        logger.error("Timeout na conversão")
        raise HTTPException(status_code=504, detail="Timeout na conversão")
    except Exception as e:
        logger.error(f"Erro na conversão: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro interno na conversão")

@app.get("/healthz")
async def health_check():
    """Endpoint de health check"""
    return "ok"

@app.post("/convert")
async def convert_docx_to_pdf_endpoint(file: UploadFile = File(...)):
    """Converte arquivo DOCX para PDF"""
    start_time = time.time()
    
    try:
        # Validação do arquivo
        validate_file(file)
        
        # Verificar tamanho do arquivo
        file_size = 0
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            while chunk := await file.read(8192):
                file_size += len(chunk)
                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="Arquivo muito grande")
                temp_file.write(chunk)
            temp_file_path = Path(temp_file.name)
        
        logger.info(f"Iniciando conversão: {file.filename}, tamanho: {file_size} bytes")
        
        # Criar diretório temporário para a conversão
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)
            
            # Mover arquivo para o diretório temporário
            input_path = temp_dir_path / sanitize_filename(file.filename)
            shutil.move(temp_file_path, input_path)
            
            # Converter para PDF
            pdf_path = convert_docx_to_pdf(input_path, temp_dir_path)
            
            # Ler o PDF gerado
            with open(pdf_path, 'rb') as pdf_file:
                pdf_content = pdf_file.read()
            
            # Calcular duração
            duration = time.time() - start_time
            logger.info(f"Conversão concluída em {duration:.2f}s")
            
            # Retornar o PDF
            filename = Path(file.filename).stem + '.pdf'
            return StreamingResponse(
                iter([pdf_content]),
                media_type='application/pdf',
                headers={
                    'Content-Disposition': f'inline; filename="{filename}"',
                    'Content-Length': str(len(pdf_content))
                }
            )
    
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Erro inesperado: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro interno do servidor")
    finally:
        # Limpar arquivo temporário se ainda existir
        if 'temp_file_path' in locals() and temp_file_path.exists():
            try:
                temp_file_path.unlink()
            except:
                pass

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
