/** Turns what the API answers (in English) into a clear sentence in Portuguese for the person using the site. */

const EXACT: Record<string, string> = {
  "Invalid credentials": "E-mail ou senha incorretos.",
  "Invalid or expired two-factor code": "Código de autenticação inválido ou expirado.",
  "Invalid or expired verification code": "Código de verificação inválido ou expirado. Peça um novo código.",
  "Email already registered": "Este e-mail já tem uma conta. Faça login ou use \"Esqueci minha senha\".",
  "Username already registered": "Este nome de usuário já está em uso. Escolha outro.",
  "User not found": "Não encontramos nenhum usuário com esses dados.",
  "Use the email code to create a password": "Sua conta usa o Google. Crie a senha pelo código enviado ao seu e-mail.",
  "Share link not found or expired": "Este link não existe mais ou já expirou. Peça um novo link a quem compartilhou.",
  "Too many share links; revoke one before making another": "Já existem muitos links neste dashboard. Revogue algum antes de criar outro.",
  "You own this dashboard": "Este dashboard é seu, não precisa de link.",
  "An owner already exists": "Já existe um dono. Esta página só cria o primeiro.",
  "An owner is already being created": "Outro cadastro de dono está em andamento. Tente de novo em instantes.",
  "You cannot manage this user": "Você não tem permissão para gerenciar este usuário.",
  "Only the owner can change roles": "Só o dono pode mudar cargos.",
  "Administrator access required": "Só administradores podem acessar esta área.",
  "No editable fields provided": "Nenhuma alteração foi informada.",
  "Read-only access": "Você só pode visualizar este dashboard, sem editar.",
  "You cannot invite yourself": "Você não pode convidar a si mesmo.",
  "Chart not found in this dashboard": "Esse gráfico não existe neste dashboard.",
  "Dashboard analysis context not found or expired": "A análise deste dashboard expirou. Gere o dashboard novamente.",
  "Data source does not belong to the current user": "Essa fonte de dados não pertence à sua conta.",
  "Data source does not contain analyzable data": "Essa fonte de dados não tem dados que possam ser analisados.",
  "Provide exactly one of file or data_source_id": "Envie um arquivo ou escolha uma fonte de dados, não os dois.",
  "Only marking a notification as read is supported": "Só é possível marcar a notificação como lida.",
  "The dashboard context could not be read": "Não foi possível abrir a análise do dashboard. Tente novamente.",
  "The dashboard context could not be saved": "Não foi possível salvar a análise do dashboard. Tente novamente.",
  "Session store unavailable": "O serviço de sessão está indisponível. Tente novamente em instantes.",
  "Refresh token user does not exist": "Sua sessão não é mais válida. Faça login novamente.",
  "Rate limit exceeded": "Muitas tentativas em pouco tempo. Aguarde um instante e tente de novo.",
  "Invalid or expired token": "Sua sessão expirou. Faça login novamente.",
  "Authentication token required": "Faça login para continuar.",
  "Authentication token expired": "Sua sessão expirou. Faça login novamente.",
  "Invalid authentication token": "Sua sessão não é válida. Faça login novamente.",
  "Authenticated user does not exist": "Sua conta não foi encontrada. Faça login novamente.",
  "Two-factor authentication cookie required": "Faça login novamente para receber o código.",
  "Two-factor authentication cookie expired": "O tempo para pedir o código acabou. Faça login novamente.",
  "Invalid Google credential": "Não foi possível confirmar sua conta Google. Tente novamente.",
  "Your Google email is not verified": "O e-mail da sua conta Google não está verificado.",
  "Google sign-in is not configured": "O login com Google não está disponível no momento.",
  "Google is unavailable, try again later": "O Google não respondeu. Tente novamente em instantes.",
  "This email already has an account": "Este e-mail já tem uma conta. Use o login para entrar.",
  "Internal server error": "Ocorreu um erro inesperado. Tente novamente em instantes.",
  "Database operation failed": "Ocorreu um erro ao salvar ou buscar seus dados. Tente novamente.",
  "Database unavailable": "O banco de dados está indisponível. Tente novamente em instantes.",
  "Cache unavailable": "O serviço está temporariamente indisponível. Tente novamente em instantes.",
  "Password could not be processed": "Não foi possível processar a senha. Tente novamente.",
  "Not Found": "Não encontramos o que você procurou.",
  "Method Not Allowed": "Essa ação não é permitida.",
  "Forbidden": "Você não tem permissão para fazer isso.",
  "Unauthorized": "Faça login para continuar.",

  // Files and queries
  "The file is empty": "O arquivo está vazio.",
  "The file could not be read": "Não foi possível ler o arquivo. Confira se ele não está corrompido.",
  "The file has no columns or no rows": "O arquivo não tem colunas ou linhas de dados.",
  "The JSON file is invalid": "O arquivo JSON é inválido.",
  "The JSON file must be a list of objects": "O arquivo JSON precisa ser uma lista de objetos.",
  "Unsupported file type; use CSV, JSON, XLS, XLSX or Parquet": "Tipo de arquivo não aceito. Use CSV, JSON, XLS, XLSX ou Parquet.",
  "The database URL and the query are required": "Informe o endereço do banco e a consulta.",
  "The data source is not a database source": "Essa fonte de dados não é um banco de dados.",
  "The source has no connection or no query": "Essa fonte de dados não tem conexão ou consulta.",
  "The database URL is not valid": "O endereço do banco de dados não é válido.",
  "The database URL needs host, database and username": "O endereço do banco precisa ter servidor, nome do banco e usuário.",
  "Could not run the query on the database; check the connection and the query": "Não foi possível executar a consulta. Confira a conexão e o texto da consulta.",
  "Only one SQL statement is allowed": "Use apenas uma consulta SQL por vez.",
  "Only read-only SQL queries are allowed": "Só são permitidas consultas de leitura.",
  "The SQL query is not valid PostgreSQL": "A consulta SQL não é válida.",
  "The SQL query is required": "Digite a consulta SQL.",
  "The SQL query must read data with SELECT": "A consulta precisa começar com SELECT.",
};

const NAMES: Record<string, string> = {
  Chart: "O gráfico",
  "Chart setting": "A configuração do gráfico",
  Collaboration: "A colaboração",
  "Collaborator user": "O usuário convidado",
  Conversation: "A conversa",
  Dashboard: "O dashboard",
  "Data source": "A fonte de dados",
  Message: "A mensagem",
  Notification: "A notificação",
  "Pending collaboration": "O convite pendente",
  User: "O usuário",
};

const FIELDS: Record<string, string> = { Email: "e-mail", Username: "nome de usuário" };

const BY_STATUS: Record<number, string> = {
  400: "Não foi possível concluir. Confira os dados e tente novamente.",
  401: "Faça login para continuar.",
  403: "Você não tem permissão para fazer isso.",
  404: "Não encontramos o que você procurou.",
  409: "Isso já existe ou entra em conflito com outro registro.",
  413: "O arquivo é grande demais.",
  422: "Alguns dados estão inválidos. Confira e tente novamente.",
  429: "Muitas tentativas em pouco tempo. Aguarde um instante e tente de novo.",
  500: "Ocorreu um erro inesperado. Tente novamente em instantes.",
  502: "Um serviço externo não respondeu. Tente novamente em instantes.",
  503: "O serviço está indisponível no momento. Tente novamente em instantes.",
};

/** Messages of the form check of the API (pydantic), in the words a person would use. */
function validation(message: string): string | null {
  let match: RegExpMatchArray | null;
  if (/attachment|image is too large|at most \d{6,} characters|match(es)? .*base64/i.test(message)) return "O anexo é grande demais ou não é aceito. Envie imagens menores e áudios de até 2 minutos.";
  if ((match = message.match(/at least (\d+) characters?/i))) return `Use pelo menos ${match[1]} caracteres.`;
  if ((match = message.match(/at most (\d+) characters?/i))) return `Use no máximo ${match[1]} caracteres.`;
  if (/valid email/i.test(message)) return "Digite um e-mail válido.";
  if (/must use @gmail\.com/i.test(message)) return "O e-mail precisa terminar com @gmail.com.";
  if (/uppercase letter/i.test(message)) return "A senha precisa ter pelo menos uma letra maiúscula.";
  if (/lowercase letter/i.test(message)) return "A senha precisa ter pelo menos uma letra minúscula.";
  if (/contain a number/i.test(message)) return "A senha precisa ter pelo menos um número.";
  if (/must not exceed 72/i.test(message)) return "A senha é longa demais.";
  if (/match(es)? (the )?(required )?pattern/i.test(message)) return "Há caracteres que não são permitidos.";
  if (/field required/i.test(message)) return "Preencha todos os campos obrigatórios.";
  if (/greater than/i.test(message)) return "Digite um valor maior.";
  if (/less than/i.test(message)) return "Digite um valor menor.";
  if (/verification code|6 digits|code must/i.test(message)) return "O código precisa ter 6 dígitos.";
  if (/cannot be null/i.test(message)) return "Preencha todos os campos obrigatórios.";
  return null;
}

/** True when the text already looks Portuguese (written by the frontend), so it is shown as it is. */
const looksPortuguese = (text: string) => /[ãõçáéíóúâêô]|\b(não|você|erro|senha|usuário)\b/i.test(text);

export function translateApiMessage(message: string, status: number): string {
  const text = message.trim();
  if (EXACT[text]) return EXACT[text];

  let match: RegExpMatchArray | null;
  if ((match = text.match(/^Account banned(?:: (.+))?$/s))) return match[1] ? `Sua conta foi suspensa. Motivo: ${match[1]}` : "Sua conta foi suspensa. Fale com um administrador.";
  if ((match = text.match(/^You cannot (.+) your own account$/))) return "Você não pode fazer isso com a sua própria conta.";
  if ((match = text.match(/^Email already registered\b/))) return EXACT["Email already registered"];
  if ((match = text.match(/^(Email|Username) already registered$/))) return `Este ${FIELDS[match[1]]} já está em uso.`;
  if ((match = text.match(/^(.+) not found$/))) return `${NAMES[match[1]] ?? "O item"} não foi encontrado.`;
  if ((match = text.match(/larger than (\d+) MiB/))) return `O arquivo é maior que ${match[1]} MB.`;
  if ((match = text.match(/returns more than (\d+) rows/))) return `A consulta retorna mais de ${match[1]} linhas. Limite a consulta.`;
  if ((match = text.match(/must start with (\S+)/))) return `O endereço do banco precisa começar com ${match[1]}`;

  const checked = validation(text);
  if (checked) return checked;

  if (looksPortuguese(text)) return text;
  return BY_STATUS[status] ?? "Algo deu errado. Tente novamente.";
}
