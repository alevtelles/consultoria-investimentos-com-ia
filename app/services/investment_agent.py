# Serviço do Agente de Investimentos - Versão sem erros do Pylance
import os
from typing import Dict, List, Any
from datetime import datetime

# Importações do LangChain
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

# Importações locais
from ..models.user import User, PerfilRisco, ObjetivoInvestimento


class InvestmentAgentService:
    """
    Serviço do agente de investimentos - versão final sem erros
    """

    def __init__(self):
        # Inicializar LLM com configuração correta
        openai_key = os.getenv("OPENAI_API_KEY")
        if not openai_key:
            raise ValueError("OPENAI_API_KEY não está configurada")

        self.llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.7,
            openai_api_key=openai_key,  # Usar o parâmetro correto
        )

        # Mapeamentos de labels
        self.perfil_labels = {
            PerfilRisco.CONSERVADOR: "Conservador",
            PerfilRisco.MODERADO: "Moderado",
            PerfilRisco.ARROJADO: "Arrojado",
        }

        self.objetivo_labels = {
            ObjetivoInvestimento.RESERVA_EMERGENCIA: "Reserva de Emergência",
            ObjetivoInvestimento.APOSENTADORIA: "Aposentadoria",
            ObjetivoInvestimento.COMPRA_IMOVEL: "Compra de Imóvel",
            ObjetivoInvestimento.EDUCACAO: "Educação",
            ObjetivoInvestimento.RENDA_EXTRA: "Renda Extra",
            ObjetivoInvestimento.CRESCIMENTO_PATRIMONIO: "Crescimento do Patrimônio",
        }

        # Sistema de prompts especializado
        self.system_prompts = {
            "analista": """Você é um analista de perfil de investidor experiente com 15 anos de mercado.
            Especialista em análise de perfil de risco e adequação de investimentos.
            Sua missão é entender profundamente as necessidades e limitações do cliente.""",
            "estrategista": """Você é um gestor de fundos com expertise em alocação de ativos.
            Conhece profundamente os produtos financeiros do mercado brasileiro:
            Tesouro Direto, CDBs, LCIs, LCAs, fundos de investimento, ações, FIIs e criptomoedas.
            Sempre considera o perfil de risco e objetivos do cliente.""",
            "educador": """Você é um educador financeiro apaixonado por democratizar investimentos.
            Tem o dom de explicar conceitos complexos de forma simples e acessível.
            Sempre adapta a linguagem ao nível de conhecimento do cliente.""",
        }

    def _get_user_context(self, user: User) -> str:
        """Preparar contexto do usuário para o LLM"""

        # Extrair valores seguros dos atributos do usuário
        perfil_risco_label = "Não definido"
        if user.perfil_risco is not None:
            # Comparar diretamente com os valores do enum
            if user.perfil_risco == PerfilRisco.CONSERVADOR:
                perfil_risco_label = "Conservador"
            elif user.perfil_risco == PerfilRisco.MODERADO:
                perfil_risco_label = "Moderado"
            elif user.perfil_risco == PerfilRisco.ARROJADO:
                perfil_risco_label = "Arrojado"

        objetivo_label = "Não definido"
        if user.objetivo_investimento is not None:
            # Comparar diretamente com os valores do enum
            if user.objetivo_investimento == ObjetivoInvestimento.RESERVA_EMERGENCIA:
                objetivo_label = "Reserva de Emergência"
            elif user.objetivo_investimento == ObjetivoInvestimento.APOSENTADORIA:
                objetivo_label = "Aposentadoria"
            elif user.objetivo_investimento == ObjetivoInvestimento.COMPRA_IMOVEL:
                objetivo_label = "Compra de Imóvel"
            elif user.objetivo_investimento == ObjetivoInvestimento.EDUCACAO:
                objetivo_label = "Educação"
            elif user.objetivo_investimento == ObjetivoInvestimento.RENDA_EXTRA:
                objetivo_label = "Renda Extra"
            elif (
                user.objetivo_investimento
                == ObjetivoInvestimento.CRESCIMENTO_PATRIMONIO
            ):
                objetivo_label = "Crescimento do Patrimônio"

        # Valores seguros com verificação de None
        renda_mensal = user.renda_mensal if user.renda_mensal is not None else 0
        patrimonio_atual = (
            user.patrimonio_atual if user.patrimonio_atual is not None else 0
        )
        valor_investir_mensal = (
            user.valor_investir_mensal if user.valor_investir_mensal is not None else 0
        )
        prazo_investimento = (
            user.prazo_investimento if user.prazo_investimento is not None else 0
        )

        # Verificação segura do booleano
        tem_experiencia = (
            user.tem_experiencia_investimentos
            if user.tem_experiencia_investimentos is not None
            else False
        )

        return f"""
        PERFIL DO CLIENTE:
        - Nome: {user.nome}
        - Renda Mensal: R$ {renda_mensal:,.2f}
        - Patrimônio Atual: R$ {patrimonio_atual:,.2f}
        - Valor para Investir Mensalmente: R$ {valor_investir_mensal:,.2f}
        - Perfil de Risco: {perfil_risco_label}
        - Objetivo Principal: {objetivo_label}
        - Prazo do Investimento: {prazo_investimento} meses
        - Experiência com Investimentos: {"Sim" if tem_experiencia else "Não"}
        """

    def _analyze_profile(self, user: User) -> str:
        """Análise do perfil do usuário"""
        context = self._get_user_context(user)

        messages = [
            SystemMessage(content=self.system_prompts["analista"]),
            HumanMessage(
                content=f"""
            {context}
            
            Por favor, analise este perfil de investidor e forneça:
            1. Resumo do perfil de risco
            2. Adequação dos objetivos ao prazo
            3. Capacidade de investimento
            4. Principais considerações para este perfil
            
            Seja direto e prático.
            """
            ),
        ]

        try:
            response = self.llm.invoke(messages)
            return (
                str(response.content) if hasattr(response, "content") else str(response)
            )
        except Exception as e:
            return f"Erro na análise de perfil: {str(e)}"

    def _create_portfolio_suggestion(self, user: User, profile_analysis: str) -> str:
        """Criar sugestão de portfólio"""
        context = self._get_user_context(user)

        messages = [
            SystemMessage(content=self.system_prompts["estrategista"]),
            HumanMessage(
                content=f"""
            {context}
            
            ANÁLISE DE PERFIL:
            {profile_analysis}
            
            Com base neste perfil, crie uma sugestão detalhada de portfólio incluindo:
            
            1. ALOCAÇÃO RECOMENDADA:
            - Percentual para renda fixa (Tesouro Direto, CDBs, LCIs)
            - Percentual para renda variável (ações, fundos)
            - Percentual para reserva de emergência
            
            2. PRODUTOS ESPECÍFICOS:
            - 3-5 produtos específicos recomendados
            - Justificativa para cada escolha
            
            3. ESTRATÉGIA:
            - Como fazer os aportes mensais
            - Quando reavaliar a estratégia
            
            4. EXPECTATIVAS:
            - Rentabilidade esperada anual
            - Principais riscos
            
            Foque em produtos acessíveis do mercado brasileiro.
            """
            ),
        ]

        try:
            response = self.llm.invoke(messages)
            return (
                str(response.content) if hasattr(response, "content") else str(response)
            )
        except Exception as e:
            return f"Erro na criação de portfólio: {str(e)}"

    def _provide_education(self, user: User, portfolio_suggestion: str) -> str:
        """Fornecer educação financeira"""
        tem_experiencia = (
            user.tem_experiencia_investimentos
            if user.tem_experiencia_investimentos is not None
            else False
        )

        messages = [
            SystemMessage(content=self.system_prompts["educador"]),
            HumanMessage(
                content=f"""
            USUÁRIO: {user.nome}
            EXPERIÊNCIA: {"Tem experiência" if tem_experiencia else "Iniciante"}
            
            PORTFÓLIO SUGERIDO:
            {portfolio_suggestion}
            
            Agora forneça orientações educativas sobre:
            
            1. CONCEITOS BÁSICOS (adapte ao nível do usuário):
            - Como funcionam os produtos sugeridos
            - Diferença entre risco e rentabilidade
            - Importância da diversificação
            
            2. PRIMEIROS PASSOS PRÁTICOS:
            - Por onde começar
            - Como abrir conta em corretora
            - Como fazer o primeiro investimento
            
            3. DICAS IMPORTANTES:
            - Erros comuns a evitar
            - Como acompanhar os investimentos
            
            Use linguagem simples e exemplos práticos.
            """
            ),
        ]

        try:
            response = self.llm.invoke(messages)
            return (
                str(response.content) if hasattr(response, "content") else str(response)
            )
        except Exception as e:
            return f"Erro na educação financeira: {str(e)}"

    async def processar_consulta(self, user: User, mensagem: str) -> Dict[str, Any]:
        """
        Processar consulta do usuário
        """
        print(f"Processando consulta para {user.nome}: {mensagem[:50]}...")

        try:
            # Verificar se a chave da OpenAI está configurada
            openai_key = os.getenv("OPENAI_API_KEY")
            if not openai_key or not openai_key.strip():
                return {
                    "resposta": "A chave da API OpenAI não está configurada. Configure a variável OPENAI_API_KEY no arquivo .env",
                    "sugestoes": [
                        "Configure a chave da OpenAI",
                        "Verifique o arquivo .env",
                    ],
                    "requer_mais_informacoes": True,
                    "proximo_passo": "Configurar credenciais da OpenAI",
                }

            # Processar mensagem baseado em palavras-chave
            mensagem_lower = mensagem.lower()

            if any(
                keyword in mensagem_lower for keyword in ["perfil", "analis", "adequa"]
            ):
                # Análise de perfil
                resposta = self._analyze_profile(user)
                tipo_resposta = "análise_perfil"

            elif any(
                keyword in mensagem_lower
                for keyword in ["portfólio", "portfolio", "sugest", "recomend", "aloca"]
            ):
                # Sugestão de portfólio
                profile_analysis = self._analyze_profile(user)
                resposta = self._create_portfolio_suggestion(user, profile_analysis)
                tipo_resposta = "sugestão_portfólio"

            elif any(
                keyword in mensagem_lower
                for keyword in ["explicar", "educar", "como funciona", "conceito"]
            ):
                # Educação financeira
                profile_analysis = self._analyze_profile(user)
                portfolio_suggestion = self._create_portfolio_suggestion(
                    user, profile_analysis
                )
                resposta = self._provide_education(user, portfolio_suggestion)
                tipo_resposta = "educação_financeira"

            else:
                # Resposta geral usando contexto do usuário
                context = self._get_user_context(user)
                messages = [
                    SystemMessage(
                        content="""Você é um consultor de investimentos experiente e educador financeiro.
                    Responda de forma clara, prática e educativa. Sempre considere o perfil do cliente."""
                    ),
                    HumanMessage(
                        content=f"""
                    {context}
                    
                    PERGUNTA DO CLIENTE: {mensagem}
                    
                    Responda considerando o perfil específico deste cliente.
                    """
                    ),
                ]

                response = self.llm.invoke(messages)
                resposta = (
                    str(response.content)
                    if hasattr(response, "content")
                    else str(response)
                )
                tipo_resposta = "consulta_geral"

            # Gerar sugestões de próximas perguntas
            sugestoes = self._get_suggestions(tipo_resposta)

            return {
                "resposta": resposta,
                "sugestoes": sugestoes,
                "requer_mais_informacoes": False,
                "proximo_passo": self._get_next_step(tipo_resposta),
                "tipo_resposta": tipo_resposta,
                "data_processamento": datetime.now().isoformat(),
            }

        except Exception as e:
            print(f"Erro no processamento: {str(e)}")
            return {
                "resposta": f"Desculpe, ocorreu um erro: {str(e)}. Nossa equipe foi notificada.",
                "sugestoes": [
                    "Tente reformular sua pergunta",
                    "Pergunte sobre seu perfil de investidor",
                ],
                "requer_mais_informacoes": False,
                "proximo_passo": "Aguarde resolução do problema técnico",
            }

    def _get_suggestions(self, tipo_resposta: str) -> List[str]:
        """Gerar sugestões baseadas no tipo de resposta"""
        suggestions_map = {
            "análise_perfil": [
                "Sugira um portfólio para mim",
                "Quais produtos são melhores para meu perfil?",
                "Como posso melhorar meu perfil de investidor?",
            ],
            "sugestão_portfólio": [
                "Como implementar essa estratégia?",
                "Explique mais sobre Tesouro Direto",
                "Qual corretora recomenda?",
            ],
            "educação_financeira": [
                "Como acompanhar meus investimentos?",
                "Quando devo reavaliar minha estratégia?",
                "Como calcular a rentabilidade?",
            ],
            "consulta_geral": [
                "Analise meu perfil completo",
                "Sugira investimentos específicos",
                "Explique conceitos básicos",
            ],
        }

        return suggestions_map.get(
            tipo_resposta,
            [
                "Analise meu perfil de investidor",
                "Sugira um portfólio para mim",
                "Explique sobre investimentos básicos",
            ],
        )

    def _get_next_step(self, tipo_resposta: str) -> str:
        """Sugerir próximo passo baseado no tipo de resposta"""
        steps_map = {
            "análise_perfil": "Considere solicitar uma sugestão de portfólio personalizada",
            "sugestão_portfólio": "Comece implementando gradualmente as recomendações",
            "educação_financeira": "Pratique com pequenos valores antes de grandes investimentos",
            "consulta_geral": "Continue explorando diferentes aspectos dos investimentos",
        }

        return steps_map.get(
            tipo_resposta, "Continue fazendo perguntas para aprofundar seu conhecimento"
        )
