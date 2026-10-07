import { useMemo, useState } from "react";
import { mensagemAtividadeResolvida, mensagemNovaAtividade, normalizarNumero, whatsappUrl } from "./whatsapp";

const hoje = new Date().toISOString().slice(0, 10);

export default function App() {
  const [modo, setModo] = useState("livre");
  const [numero, setNumero] = useState("");
  const [nome, setNome] = useState("");
  const [atividade, setAtividade] = useState("");
  const [data, setData] = useState(hoje);
  const [mensagem, setMensagem] = useState("");
  const [erro, setErro] = useState("");

  const texto = useMemo(() => {
    if (modo === "nova") return mensagemNovaAtividade({ colaborador: nome || "Colega", descricao: atividade || "", data });
    if (modo === "resolvida") return mensagemAtividadeResolvida({ colaborador: nome || "", descricao: atividade || "", data });
    return mensagem;
  }, [modo, nome, atividade, data, mensagem]);

  const enviar = () => {
    const destino = normalizarNumero(numero);
    if (destino.length < 8) return setErro("Introduza um número de WhatsApp válido, incluindo o indicativo se necessário.");
    if (!texto.trim()) return setErro("Escreva uma mensagem antes de continuar.");
    setErro("");
    window.open(whatsappUrl(texto, destino), "_blank", "noopener,noreferrer");
  };

  return (
    <main className="pagina">
      <section className="cartao">
        <div className="marca"><span>◉</span> WhatsApp Sender</div>
        <h1>Envie uma mensagem pelo WhatsApp</h1>
        <p className="introducao">Uma aplicação independente. O envio abre uma conversa no WhatsApp Web ou na aplicação WhatsApp.</p>

        <label>Tipo de mensagem
          <select value={modo} onChange={(e) => setModo(e.target.value)}>
            <option value="livre">Mensagem livre</option>
            <option value="nova">Nova atividade</option>
            <option value="resolvida">Atividade resolvida</option>
          </select>
        </label>
        <label>Número de WhatsApp
          <input value={numero} onChange={(e) => setNumero(e.target.value)} placeholder="Ex.: 84 123 4567 ou +258 84 123 4567" inputMode="tel" />
        </label>

        {modo !== "livre" && <div className="campos-modelo">
          <label>{modo === "nova" ? "Nome do colaborador" : "Nome do colaborador"}
            <input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Nome" />
          </label>
          <label>Atividade
            <input value={atividade} onChange={(e) => setAtividade(e.target.value)} placeholder="Descrição da atividade" />
          </label>
          <label>Data
            <input type="date" value={data} onChange={(e) => setData(e.target.value)} />
          </label>
        </div>}

        <label>Mensagem
          <textarea value={modo === "livre" ? mensagem : texto} onChange={(e) => setMensagem(e.target.value)} readOnly={modo !== "livre"} placeholder="Escreva a sua mensagem" rows="8" />
        </label>
        {erro && <p className="erro" role="alert">{erro}</p>}
        <button type="button" onClick={enviar}>Abrir no WhatsApp</button>
        <p className="nota">Para números moçambicanos com 9 dígitos iniciados por 8, o indicativo +258 é acrescentado automaticamente.</p>
      </section>
    </main>
  );
}
