using System;
using UnityEngine;
using Assets.Scripts.Core.Logica.Foco;

[RequireComponent(typeof(Camera))]
public class SeguirMovimientoGameObject : MonoBehaviour
{
    private Camera cam;
    private Transform target;
    private GameObject bot;

    public float deadZoneRadius = 100f; // Radio en pixeles del circulo central
    public float smoothTime = 0.25f;
    private Vector3 velocity = Vector3.zero;

    public Vector3 offset = new(0, 0, -10);

    private float timer = 0f;
    private long _idElementoSeguido = -1;
    private Transform _dummyTarget;

    public bool EstaSiguiendo => _idElementoSeguido > 0 || target != null;
    public long IdElementoSeguido => _idElementoSeguido;

    void Awake()
    {
    }

    void Start()
    {
        cam = GetComponent<Camera>();
        bot = null;
    }

    void LateUpdate()
    {
        if (_idElementoSeguido > 0)
        {
            ActualizarPosicionDummy();
        }

        if (target == null) return;

        timer += Time.deltaTime;

        // Convertimos la posicion del target a pantalla
        Vector3 targetScreenPos = cam.WorldToScreenPoint(target.position);

        // Centro de la pantalla
        Vector2 screenCenter = new(Screen.width / 2f, Screen.height / 2f);

        // Distancia entre el target y el centro
        float dist = Vector2.Distance(targetScreenPos, screenCenter);

        // Si esta dentro del circulo, no movemos la camara
        if (dist < deadZoneRadius) return;

        // Si esta fuera, movemos la camara suavemente hacia el objetivo
        Vector3 desiredPosition = target.position + offset;

        transform.position = Vector3.SmoothDamp(
            transform.position,
            desiredPosition,
            ref velocity,
            smoothTime
        );

        if (timer < 0.1f) return;
        timer = 0f;
    }

    public void SeguirElemento(long idElemento)
    {
        _idElementoSeguido = idElemento;
        if (_dummyTarget == null)
        {
            var dummyGo = new GameObject("__CamaraTargetDummy");
            dummyGo.hideFlags = HideFlags.HideAndDontSave;
            _dummyTarget = dummyGo.transform;
        }

        ActualizarPosicionDummy();
        target = _dummyTarget;
    }

    public void SeguirConCamara(GameObject newTarget)
    {
        _idElementoSeguido = -1;
        bot = null;
        if (newTarget == null)
        {
            target = null;
            return;
        }
        SetBot_A_Actualizar(newTarget);
        target = newTarget.transform;
    }

    public void DejarDeSeguirConCamara()
    {
        _idElementoSeguido = -1;
        target = null;
        bot = null;
    }

    private void ActualizarPosicionDummy()
    {
        if (_idElementoSeguido <= 0 || _dummyTarget == null) return;

        var traductor = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
        if (traductor != null && traductor.TryBuscarElementoPorId(_idElementoSeguido, out var elem))
        {
            if (elem?.Elemento?.Casilla != null && traductor.Tilemap != null)
            {
                var cellPos = new Vector3Int(elem.Elemento.Casilla.X, elem.Elemento.Casilla.Y, 0);
                Vector3 worldPos = traductor.Tilemap.CellToWorld(cellPos) + (Vector3)(traductor.Tilemap.cellSize * 0.5f);
                _dummyTarget.position = worldPos;
            }
        }
    }

    /* 
     *  Me aseguro de lo que se pasa sea un bot
     */
    public void SetBot_A_Actualizar(GameObject objeto)
    {
        bot = objeto;
    }
}