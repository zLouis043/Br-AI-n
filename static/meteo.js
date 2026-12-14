// recuperiamo gli elementi che mi servono tramite id da home.html
const form = document.getElementById("meteo-form");
const inputCitta = document.getElementById("citta");
const stato = document.getElementById("meteo-stato");
const titolo = document.getElementById("meteo-titolo");
const contenitore = document.getElementById("meteo-corpo");
const tabella = document.getElementById("meteo-tabella");

// Trasforma una data in nome del giorno e data breve in italiano.
function formattaData(dataIso) {
  // aggiungiamo "T12:00:00" per evitare che il fuso orario sposti
  // la data al giorno prima o dopo
  const data = new Date(dataIso + "T12:00:00");
  const giorno = data.toLocaleDateString("it-IT", { weekday: "long" });
  const dataBreve = data.toLocaleDateString("it-IT", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric"
  });

  return {
    // toLocaleDateString restituisce il nome in minuscolo, metto la maiuscola come prima lettera
    giorno: giorno.charAt(0).toUpperCase() + giorno.slice(1),
    data: dataBreve
  };
}

// Creiamo la riga di un giorno con il nome, la data e le due temperature massime e minime
function creaRiga(giorno, data, tmax, tmin) {
  const tr = document.createElement("tr");

  const tdGiorno = document.createElement("td");
  tdGiorno.textContent = giorno;

  const tdData = document.createElement("td");
  tdData.textContent = data;

  const tdMax = document.createElement("td");
  tdMax.textContent = Math.round(tmax) + " °C";

  const tdMin = document.createElement("td");
  tdMin.textContent = Math.round(tmin) + " °C";

  tr.append(tdGiorno, tdData, tdMax, tdMin);
  return tr;
}

// Funzione asincrona che cerca il meteo per la città data tramite chamata api
async function cercaMeteo(citta) {
  // Usiamo geocoding-api per recuperare le coordinate latitudine/logitudine dalla città data
  // in modo poi da derivarci da lì il meteo e 
  // encodeUIComponent per proteggere i caratteri speciali come gli spazi e accenti
  const urlGeo =
    "https://geocoding-api.open-meteo.com/v1/search?count=1&language=it&name=" +
    encodeURIComponent(citta);
  const rispGeo = await fetch(urlGeo);
  if (!rispGeo.ok) throw new Error("Errore nella ricerca della località.");
  const datiGeo = await rispGeo.json();
  // Se la città non esiste, "results" manca oppur è vuoto diamo errore 
  if (!datiGeo.results || datiGeo.results.length === 0) {
    throw new Error("Località non trovata.");
  }
  const luogo = datiGeo.results[0];

  // Da qui tramite altra chiamata api a open-meteo recuperiamo la temperatura massima e 
  // minima per 3 giorni. timezone=auto fa sì che le date siano quelle locali della città
  const urlMeteo =
    "https://api.open-meteo.com/v1/forecast?daily=temperature_2m_max,temperature_2m_min" +
    "&timezone=auto&forecast_days=3" +
    "&latitude=" + luogo.latitude +
    "&longitude=" + luogo.longitude;
  const rispMeteo = await fetch(urlMeteo);
  if (!rispMeteo.ok) throw new Error("Errore nel recupero del meteo.");
  const datiMeteo = await rispMeteo.json();

  return { luogo, daily: datiMeteo.daily };
}

// Quando l'utente invia il form, quindi clicca il pulsante o preme invio
form.addEventListener("submit", async (evento) => {
  evento.preventDefault(); // evita che la pagina si ricarichi
  const citta = inputCitta.value.trim();
  if (!citta) return;

  // ripuliamo prima i risultati precedenti e mostriamo la ricerca in conrso
  stato.textContent = "Caricamento...";
  titolo.textContent = "";
  contenitore.replaceChildren();
  tabella.hidden = true;

  // racchiudiamo tutto in un try catch per gestire eventuali fallimenti durante il percorso
  try {
    const { luogo, daily } = await cercaMeteo(citta);
    stato.textContent = "";
    titolo.textContent = luogo.name + (luogo.country ? " (" + luogo.country + ")" : "");

    // daily.time, temperature_2m_max e temperature_2m_min sono tre liste separate
    // però indicizzate allo stesso modo quindi possiamo usare lo stesso indice per tutte
    // e tre le liste.
     daily.time.forEach((dataIso, i) => {
      const f = formattaData(dataIso);
      contenitore.appendChild(
        creaRiga(
          f.giorno,
          f.data,
          daily.temperature_2m_max[i],
          daily.temperature_2m_min[i]
        )
      );
    });
    tabella.hidden = false;
  } catch (errore) {
    stato.textContent = errore.message;
    tabella.hidden = true;
  }
});