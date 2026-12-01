# Spec Delta

## Purpose

Definir o catálogo declarativo de provedores musicais e o contrato comum que
todos os adaptadores devem cumprir, sem anunciar capacidades que a plataforma
não oferece.

## ADDED Requirements

### Requirement: Catálogo declarativo de provedores

O sistema SHALL manter um registry imutável com as oito plataformas suportadas
(Spotify, YouTube, YouTube Music, Apple Music, Deezer, SoundCloud, Tidal e Amazon
Music), cada uma com identificador único, nome, nível de suporte, status de
acesso, modos de autenticação, capacidades, hosts de API e limites.

#### Scenario: Consulta do catálogo
- **WHEN** a aplicação pede os provedores disponíveis
- **THEN** recebe descritores imutáveis, sem duplicidade de identificador e sem
  campos mutáveis compartilhados

#### Scenario: Provedor sem API pública
- **WHEN** a plataforma não oferece API pública de catálogo
- **THEN** o descritor declara suporte somente a link e não anuncia busca,
  biblioteca ou reprodução

### Requirement: Capacidades honradas pelo adaptador

O sistema SHALL declarar em cada descritor apenas capacidades implementadas pelo
adaptador correspondente e SHALL lançar `UnsupportedCapability` ao invocar uma
capacidade ausente.

#### Scenario: Capacidade não declarada
- **WHEN** um chamador tenta listar playlists em um provedor sem `PLAYLIST_READ`
- **THEN** a chamada falha com `UnsupportedCapability`, sem requisição de rede e
  sem devolver resultado vazio como se fosse sucesso

#### Scenario: Capacidade declarada
- **WHEN** a capacidade está no descritor e o adaptador implementa o método
- **THEN** a chamada usa o transporte injetado e devolve tipos do contrato

### Requirement: Contrato comum de adaptador

O sistema SHALL definir um ABC de leitura com busca de faixas, consulta de faixa,
listagem de álbum, listagem de playlists e consulta de playlist, todos com
paginação limitada e tipos imutáveis.

#### Scenario: Adaptador conforme
- **WHEN** um adaptador passa no harness de contrato
- **THEN** respeita limites de página, deduplica ids remotos e devolve somente
  campos normalizados do contrato

#### Scenario: Adaptador incompleto
- **WHEN** um adaptador declara uma capacidade mas não implementa o método
- **THEN** o harness de contrato falha antes de o adaptador ser registrado para uso

### Requirement: Status de acesso explícito

O sistema SHALL distinguir acesso público, cadastro de aplicativo, aprovação de
parceiro e ausência de API pública, sem tratar aprovação pendente como acesso
garantido.

#### Scenario: Aprovação pendente
- **WHEN** um provedor exige aprovação de parceiro e ela não foi confirmada
- **THEN** o descritor permanece em modo link e a UI não oferece conexão de conta

#### Scenario: Aplicativo registrado
- **WHEN** o operador configura credenciais de um aplicativo aprovado
- **THEN** o adaptador pode anunciar as capacidades cobertas por esse contrato,
  sem anunciar playback protegido

### Requirement: Núcleo independente da interface

O sistema SHALL manter `core/providers/` importável sem Streamlit, Pygame, API
FastAPI ou acesso de rede durante a importação.

#### Scenario: Importação do núcleo
- **WHEN** um teste importa `core.providers` em ambiente sem servidor web
- **THEN** nenhuma conexão, tela, job ou leitura de credencial é iniciada

### Requirement: Mapeamento para a biblioteca

O sistema SHALL converter uma faixa remota em registro externo compatível com a
biblioteca, com ID estável derivado de provedor e ID remoto, sem gravar dados.

#### Scenario: Faixa remota convertida
- **WHEN** uma faixa remota válida é mapeada
- **THEN** o registro usa `source_type="external"`, URL web HTTPS, título e
  artista normalizados, duração em segundos e ID determinístico

#### Scenario: Faixa remota inválida
- **WHEN** título, ID remoto ou URL web são inválidos
- **THEN** o mapeamento falha sem criar registro parcial
