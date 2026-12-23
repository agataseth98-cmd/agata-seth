"""Os testes nunca tocam o estado real do Conselho em Rede.

Sem isto, qualquer teste que chama uma rota /api/relay-council/* abria o state.sqlite3 de producao: o construtor do
Council marca como 'unknown' todo envio 'running' ("sobreviver a restart nao e autorizacao para repetir"), e um
pytest rodado enquanto o Humano aprovava envios derrubou um envio em andamento (16/12/2026, 15:27).
"""
import os
import tempfile

os.environ["AGATA_RELAY_COUNCIL_DATA_DIR"] = tempfile.mkdtemp(prefix="agata-conselho-teste-")
