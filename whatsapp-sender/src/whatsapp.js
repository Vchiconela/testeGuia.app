export const normalizarNumero = (numero) => {
  let digitos = String(numero || "").replace(/\D/g, "");
  if (digitos.startsWith("00")) digitos = digitos.slice(2);
  if (digitos.startsWith("0")) digitos = digitos.slice(1);

  // Números móveis moçambicanos guardados sem indicativo internacional.
  if (/^8\d{8}$/.test(digitos)) digitos = `258${digitos}`;
  return digitos;
};

export const whatsappUrl = (mensagem, numero) => {
  const destinatario = normalizarNumero(numero);
  return `https://wa.me/${destinatario}?text=${encodeURIComponent(mensagem)}`;
};

export const mensagemNovaAtividade = ({ colaborador, descricao, data }) => [
  `Olá, *${colaborador}*. Foi-lhe atribuída uma nova atividade.`,
  "",
  `*Atividade:* ${descricao}`,
  `*Data:* ${String(data || "").split("-").reverse().join("/")}`,
  "*Estado:* Pendente",
  "",
  "Consulte a Agenda para acompanhar e atualizar o estado.",
].join("\n");

export const mensagemAtividadeResolvida = ({ colaborador, descricao, data }) => [
  "Olá, Admin. A atividade abaixo foi marcada como resolvida.",
  "",
  `*Colaborador:* ${colaborador}`,
  `*Atividade:* ${descricao}`,
  `*Data:* ${String(data || "").split("-").reverse().join("/")}`,
  "*Estado:* Resolvida",
].join("\n");
