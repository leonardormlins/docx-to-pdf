# DOCX to PDF Converter

Web service HTTP que converte arquivos DOCX para PDF usando LibreOffice headless.

## Funcionalidades

- **POST /convert**: Converte arquivo DOCX para PDF
- **GET /healthz**: Health check endpoint
- Validação de tipo de arquivo (.docx apenas)
- Limite de tamanho: 20 MB
- Timeout de conversão: 90 segundos
- Logging detalhado
- Segurança: usuário não-root, sanitização de nomes de arquivo

## Requisitos

- Docker
- Arquivo DOCX para teste

## Uso Local

### Build e execução

```bash
# Build da imagem
docker build -t docx2pdf .

# Executar container
docker run --rm -p 8000:8000 docx2pdf
```

### Teste da API

```bash
# Health check
curl http://localhost:8000/healthz

# Conversão de arquivo
curl -F "file=@sample.docx" http://localhost:8000/convert -o out.pdf
```

## Deploy no Render

1. Conecte seu repositório GitHub ao Render
2. O arquivo `render.yaml` configurará automaticamente o serviço
3. O serviço será deployado como container Docker
4. Health check automático em `/healthz`

## Estrutura do Projeto

- `app.py`: API FastAPI principal
- `requirements.txt`: Dependências Python
- `Dockerfile`: Container Docker com LibreOffice
- `render.yaml`: Configuração para deploy no Render
- `README.md`: Este arquivo

## Validações

- ✅ Arquivo .docx válido
- ❌ Arquivo > 20 MB → HTTP 413
- ❌ Extensão inválida → HTTP 400
- ❌ Timeout > 90s → HTTP 504
- ❌ Erro de conversão → HTTP 500
