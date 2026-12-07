// Assets/Scripts/Core/Logica/Foco/TraductorMundo.cs
using System;
using System.Collections.Generic;
using System.Text;
using Assets.Scripts.Core.Entities.Elementos;
using Assets.Scripts.Core.Mundo.Datos;
using ComunicacionRemota;
using Newtonsoft.Json;
using UnityEngine;
using UnityEngine.Tilemaps;

namespace Assets.Scripts.Core.Logica.Foco
{
    /// <summary>
    /// Única fuente visual: pinta el suelo en el Tilemap y los
    /// elementos como GameObjects instanciados, a partir de
    /// ActualizacionFoco.Representar.
    ///
    /// Los elementos no pueden ir en el Tilemap porque varios pueden
    /// solaparse en la misma casilla (distinta 'capa'), y un Tilemap
    /// solo admite una tile por celda. El suelo, en cambio, no se
    /// solapa nunca, así que se queda en el Tilemap como antes.
    ///
    /// Elementos: snapshot completo por pulso, igual que el suelo — se
    /// destruyen todos los GameObjects existentes y se instancian de
    /// nuevo según el payload actual. Esto ignora deliberadamente
    /// 'id_elemento' (sin seguimiento por identidad ni pooling); si el
    /// número de elementos por pantalla crece y el coste de
    /// Destroy/Instantiate constante se nota, este es el punto a
    /// revisar (pasar a diff por id + pool).
    /// </summary>
    public class TraductorMundo : MonoBehaviour
    {
        [SerializeField] private Tilemap tilemap;
        [SerializeField] private CatalogoElementos catalogoElementos;
        [SerializeField] private CatalogoPrefabsElementos catalogoPrefabs;

        // Todos los elementos instanciados cuelgan de aquí, para poder
        // borrarlos todos de golpe en cada pulso sin tocar el resto de
        // la escena. Es un GameObject vacío creado en la escena (no un
        // prefab): se arrastra su Transform aquí desde el Inspector.
        [SerializeField] private Transform contenedorElementos;

        public Tilemap Tilemap => tilemap;

        public event Action OnDatosActualizados;

        private readonly Dictionary<Vector2Int, SueloConComportamientos> _sueloPorCasilla = new();
        private readonly Dictionary<Vector2Int, List<ElementoConComportamientos>> _elementosPorCasilla = new();
        private readonly Dictionary<long, ElementoConComportamientos> _elementosPorId = new();
        private DatosAtmosfera _atmosferaActual;
        private readonly Dictionary<string, DatosAtmosfera> _atmosferasPorRegion = new();
        public DatosTiempo TiempoActual { get; private set; }

        public bool TryObtenerSuelo(int x, int y, out SueloConComportamientos suelo) =>
            _sueloPorCasilla.TryGetValue(new Vector2Int(x, y), out suelo);

        public bool TryObtenerElementos(int x, int y, out List<ElementoConComportamientos> elementos) =>
            _elementosPorCasilla.TryGetValue(new Vector2Int(x, y), out elementos);

        public bool TryBuscarElementoPorId(long idElemento, out ElementoConComportamientos encontrado) =>
            _elementosPorId.TryGetValue(idElemento, out encontrado);

        public DatosAtmosfera ObtenerAtmosfera(int x, int y)
        {
            int ax = Mathf.FloorToInt((float)x / 10f);
            int ay = Mathf.FloorToInt((float)y / 10f);
            string key = $"{ax},{ay}";
            if (_atmosferasPorRegion.TryGetValue(key, out var atm))
                return atm;
            return _atmosferaActual;
        }

        private IFocoStream _receptor;

        // Awake (no OnEnable): ServiceLocator tiene DefaultExecutionOrder
        // -100, así que para cuando este Awake se ejecuta el registro ya
        // está poblado.
        private void Awake() => _receptor = ServiceLocator.Instance.Get<IFocoStream>();

        private void OnEnable() => _receptor.OnActualizacionRecibida += Pintar;
        private void OnDisable() => _receptor.OnActualizacionRecibida -= Pintar;

        private void Pintar(ActualizacionFoco actualizacion)
        {
            if (!actualizacion.Ok || actualizacion.Representar.IsEmpty) return;

            string json = Encoding.UTF8.GetString(actualizacion.Representar.ToByteArray());
            var payload = JsonConvert.DeserializeObject<RepresentarPayload>(json);
            if (payload == null) return;

            ActualizarModelosInternos(payload);
            PintarSuelo(payload.Suelo);
            PintarElementos(payload.Elementos);

            OnDatosActualizados?.Invoke();
        }

        private void ActualizarModelosInternos(RepresentarPayload payload)
        {
            TiempoActual = payload?.Tiempo;
            _sueloPorCasilla.Clear();
            if (payload.Suelo != null)
            {
                foreach (var s in payload.Suelo)
                {
                    if (s?.Elemento?.Casilla != null)
                    {
                        _sueloPorCasilla[new Vector2Int(s.Elemento.Casilla.X, s.Elemento.Casilla.Y)] = s;
                    }
                }
            }

            _elementosPorCasilla.Clear();
            _elementosPorId.Clear();
            if (payload.Elementos != null)
            {
                foreach (var e in payload.Elementos)
                {
                    if (e?.Elemento != null)
                    {
                        if (e.Elemento.IdElemento > 0)
                        {
                            _elementosPorId[e.Elemento.IdElemento] = e;
                        }
                        if (e.Elemento.Casilla != null)
                        {
                            var pos = new Vector2Int(e.Elemento.Casilla.X, e.Elemento.Casilla.Y);
                            if (!_elementosPorCasilla.TryGetValue(pos, out var list))
                            {
                                list = new List<ElementoConComportamientos>();
                                _elementosPorCasilla[pos] = list;
                            }
                            list.Add(e);
                        }
                    }
                }
            }

            _atmosferaActual = payload.Atmosfera;

            _atmosferasPorRegion.Clear();
            if (payload.Atmosferas != null)
            {
                foreach (var kvp in payload.Atmosferas)
                {
                    _atmosferasPorRegion[kvp.Key] = kvp.Value;
                }
            }
        }

        private void PintarSuelo(List<SueloConComportamientos> suelo)
        {
            // Snapshot completo: coherente con que el protocolo no
            // manda deltas.
            tilemap.ClearAllTiles();

            if (suelo == null) return;

            foreach (var entrada in suelo)
            {
                var elemento = entrada.Elemento;
                if (elemento == null) continue;

                TileBase tile = catalogoElementos.ObtenerTileSuelo(elemento.Clase);
                if (tile == null)
                {
                    Debug.LogWarning($"[TraductorMundo] Sin tile de suelo para clase='{elemento.Clase}'");
                    continue;
                }

                var posicionCelda = new Vector3Int(elemento.Casilla.X, elemento.Casilla.Y, 0);
                tilemap.SetTile(posicionCelda, tile);
            }
        }

        private void PintarElementos(List<ElementoConComportamientos> elementos)
        {
            // Destruir todo lo instanciado en el pulso anterior antes
            // de recrear (snapshot completo, sin diff por id).
            for (int i = contenedorElementos.childCount - 1; i >= 0; i--)
                Destroy(contenedorElementos.GetChild(i).gameObject);

            if (elementos == null) return;

            foreach (var entrada in elementos)
            {
                var elemento = entrada.Elemento;
                if (elemento == null) continue;

                GameObject prefab = catalogoPrefabs.ObtenerPrefab(elemento.Clase);
                if (prefab == null)
                {
                    Debug.LogWarning($"[TraductorMundo] Sin prefab para clase='{elemento.Clase}' (catálogo cerrado: hay que darlo de alta a mano en CatalogoPrefabsElementos)");
                    continue;
                }

                var posicionCelda = new Vector3Int(elemento.Casilla.X, elemento.Casilla.Y, 0);
                // Centro de la celda en mundo, no la esquina, para que
                // el elemento quede centrado visualmente sobre el suelo.
                Vector3 posicionMundo = tilemap.CellToWorld(posicionCelda) + (Vector3)(tilemap.cellSize * 0.5f);

                // Asunción: 'rotacion' viene en grados enteros, sobre
                // el eje Z (vista cenital/2D). Ajustar si el servidor
                // usa otra convención.
                Quaternion rotacion = Quaternion.Euler(0f, 0f, (float)elemento.Rotacion);

                var instancia = Instantiate(prefab, posicionMundo, rotacion, contenedorElementos);

                // Asunción: 'tamanho' es un factor de escala uniforme.
                if (elemento.Tamanho > 0)
                    instancia.transform.localScale = Vector3.one * elemento.Tamanho;

                // 'capa' se usa como orden de dibujado entre elementos
                // solapados en la misma casilla. Requiere que el
                // prefab tenga un SpriteRenderer en la raíz o en un
                // hijo directo; si no lo tiene, se ignora en silencio.
                var renderer = instancia.GetComponentInChildren<SpriteRenderer>();
                if (renderer != null)
                    renderer.sortingOrder = elemento.Capa;
            }
        }
    }
}
