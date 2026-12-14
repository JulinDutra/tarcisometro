// Entrada do site: carrega os JSON, monta os capítulos e liga o plantão ao vivo.
import "./styles.css";
import { abertura } from "./capitulos/abertura";
import { capAtos } from "./capitulos/atos";
import { capMetodo } from "./capitulos/metodo";
import { PlacarDoMandato } from "./capitulos/placar";
import { capPressao, type Pressao } from "./capitulos/pressao";
import { capSeguranca } from "./capitulos/seguranca";
import { capServico, type Servico } from "./capitulos/servicos";
import { Semana } from "./capitulos/semana";
import { capTrilhos } from "./capitulos/trilhos";
import { ligarAjusteDaFonte } from "./citacao";
import { carregar, carregarPlantao } from "./dados";
import { el, secao } from "./dom";
import { dataBR, ponto } from "./formato";
import { barraFixa } from "./menu";
import { PlantaoAoVivo } from "./plantao";
import type { Atos, Resumo, Seguranca, Trilhos } from "./tipos";

async function iniciar(): Promise<void> {
  ligarAjusteDaFonte();
  try {
    const [resumo, trilhos, seg, atos, plantao, servicos, pressao] = await Promise.all([
      carregar<Resumo>("resumo"), carregar<Trilhos>("trilhos"), carregar<Seguranca>("seguranca"), carregar<Atos>("atos"), carregarPlantao(),
      carregar<{ capitulos: Servico[] }>("servicos").catch(() => ({ capitulos: [] as Servico[] })),
      carregar<Pressao>("pressao").catch(() => ({ setores: [], protestos: [] })),
    ]);
    const placar = new PlacarDoMandato();
    const semana = new Semana();
    abertura(resumo, atos, seg);
    placar.desenhar(resumo.placar, plantao?.placar ? { ...plantao.placar, atualizado: plantao.atualizado } : undefined);
    semana.desenhar(plantao);
    capTrilhos(trilhos);
    capSeguranca(seg);
    servicos.capitulos.forEach(capServico);
    capAtos(atos);
    capPressao(pressao);
    capMetodo(seg, plantao);
    // atalho só para capítulo que está na página
    document.querySelectorAll<HTMLAnchorElement>(".topo nav a").forEach((a) => {
      const alvo = document.getElementById(a.hash.slice(1));
      a.hidden = !alvo || alvo.hidden;
    });
    barraFixa();
    secao("gerado-em").textContent = `Dados atualizados em ${ponto(dataBR(resumo.gerado_em, true))}`;
    const vivo = new PlantaoAoVivo({ operador: trilhos.operador, placar, semana });
    await vivo.atualizar();
    vivo.vigiar();
  } catch (err) {
    console.error(err);
    el("p", { class: "vazio" }, "Os dados não carregaram. Recarregue a página.", secao("conteudo"));
  }
}

void iniciar();
