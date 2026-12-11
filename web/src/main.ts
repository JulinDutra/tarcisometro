// Entrada do site: carrega os JSON, monta os capítulos e liga o plantão ao vivo.
import "./styles.css";
import { abertura } from "./capitulos/abertura";
import { capAtos } from "./capitulos/atos";
import { capMetodo } from "./capitulos/metodo";
import { PlacarDoMandato } from "./capitulos/placar";
import { capSeguranca } from "./capitulos/seguranca";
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
    const [resumo, trilhos, seg, atos, plantao] = await Promise.all([
      carregar<Resumo>("resumo"), carregar<Trilhos>("trilhos"), carregar<Seguranca>("seguranca"), carregar<Atos>("atos"), carregarPlantao(),
    ]);
    const placar = new PlacarDoMandato();
    const semana = new Semana();
    abertura(resumo, atos, seg);
    placar.desenhar(resumo.placar, plantao?.placar);
    semana.desenhar(plantao);
    capTrilhos(trilhos);
    capSeguranca(seg);
    capAtos(atos);
    capMetodo(seg, plantao);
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
