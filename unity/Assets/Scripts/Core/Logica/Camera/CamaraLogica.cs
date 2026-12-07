using UnityEngine;

[RequireComponent(typeof(SeguirMovimientoGameObject))]
public class CamaraLogica : MonoBehaviour
{
    public void SeguirConCamara(GameObject newTarget)
    {
        GetComponent<SeguirMovimientoGameObject>().SeguirConCamara(newTarget);
    }

    public void SeguirElemento(long idElemento)
    {
        GetComponent<SeguirMovimientoGameObject>().SeguirElemento(idElemento);
    }

    public void DejarDeSeguirConCamara()
    {
        GetComponent<SeguirMovimientoGameObject>().DejarDeSeguirConCamara();
    }

    public bool EstaSiguiendo => GetComponent<SeguirMovimientoGameObject>() != null && GetComponent<SeguirMovimientoGameObject>().EstaSiguiendo;
    public long IdElementoSeguido => GetComponent<SeguirMovimientoGameObject>() != null ? GetComponent<SeguirMovimientoGameObject>().IdElementoSeguido : -1;
}
