/*
 * QEMU USB CDC-EEM (Ethernet Emulation Model) device
 *
 * Interface unique : classe 0x02 (CDC), sous-classe 0x0c (EEM),
 * protocole 0x07 (EEM), deux points d'accès bulk (IN 0x81, OUT 0x02).
 * Chaque paquet EEM commence par un en-tête de 2 octets (petit-boutiste) :
 *   bit15 = 0 : paquet de données ; bit14 = CRC calculé (1, petit-boutiste)
 *               ou sentinelle (0, octets DE AD BE EF, comme Linux) ;
 *               bits 13..0 = longueur (trame Ethernet + 4 octets de CRC).
 *   bit15 = 1 : commande EEM ; bits 13..11 = code ; bits 10..0 = paramètre.
 *               Echo (0) -> renvoie Echo Response (1) avec la même charge utile ;
 *               les autres commandes (indications) sont ignorées.
 *
 * Écrit à partir de hw/usb/dev-network.c (usb-net).
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
 * THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

#include "qemu/osdep.h"
#include "qapi/error.h"
#include "hw/qdev-properties.h"
#include "hw/usb.h"
#include "migration/vmstate.h"
#include "desc.h"
#include "net/net.h"
#include "qemu/error-report.h"
#include "qemu/module.h"
#include "qom/object.h"
#include <zlib.h> /* crc32 */

#define EEM_VENDOR_NUM          0x0525  /* NetChip (gadget Linux g_ether) */
#define EEM_PRODUCT_NUM         0xa4a1  /* Linux-USB Ethernet Gadget */

#define USB_CDC_SUBCLASS_EEM    0x0c
#define USB_CDC_PROTO_EEM       0x07

#define EEM_EP_IN               1
#define EEM_EP_OUT              2

#define EEM_HDR_CMD             0x8000
#define EEM_HDR_CRC             0x4000
#define EEM_LEN_MASK            0x3fff
#define EEM_CMD_SHIFT           11
#define EEM_CMD_MASK            0x7
#define EEM_CMD_PARAM_MASK      0x07ff
#define EEM_CMD_ECHO            0
#define EEM_CMD_ECHO_RESPONSE   1

#define EEM_CRC_SENTINEL        0xdeadbeefU
#define EEM_FCS_LEN             4
#define EEM_MAX_FRAME           1518            /* trame Ethernet max (VLAN) */
#define EEM_BUF_SIZE            (16 * 1024 + 64)

enum {
    STRING_MANUFACTURER = 1,
    STRING_PRODUCT,
    STRING_SERIALNUMBER,
    STRING_CONFIG,
    STRING_INTERFACE,
};

static const USBDescStrings usb_eem_stringtable = {
    [STRING_MANUFACTURER]   = "QEMU",
    [STRING_PRODUCT]        = "QEMU USB CDC-EEM",
    [STRING_SERIALNUMBER]   = "1",
    [STRING_CONFIG]         = "CDC Ethernet Emulation Model",
    [STRING_INTERFACE]      = "CDC EEM",
};

#define EEM_IFACE(mps) {                                        \
        .bInterfaceNumber   = 0,                                \
        .bNumEndpoints      = 2,                                \
        .bInterfaceClass    = USB_CLASS_COMM,                   \
        .bInterfaceSubClass = USB_CDC_SUBCLASS_EEM,             \
        .bInterfaceProtocol = USB_CDC_PROTO_EEM,                \
        .iInterface         = STRING_INTERFACE,                 \
        .eps = (USBDescEndpoint[]) {                            \
            {                                                   \
                .bEndpointAddress = USB_DIR_IN | EEM_EP_IN,     \
                .bmAttributes     = USB_ENDPOINT_XFER_BULK,     \
                .wMaxPacketSize   = (mps),                      \
            }, {                                                \
                .bEndpointAddress = USB_DIR_OUT | EEM_EP_OUT,   \
                .bmAttributes     = USB_ENDPOINT_XFER_BULK,     \
                .wMaxPacketSize   = (mps),                      \
            },                                                  \
        },                                                      \
    }

static const USBDescIface desc_iface_eem_full = EEM_IFACE(64);
static const USBDescIface desc_iface_eem_high = EEM_IFACE(512);

static const USBDescDevice desc_device_eem_full = {
    .bcdUSB             = 0x0200,
    .bDeviceClass       = 0,     /* classe définie par l'interface */
    .bMaxPacketSize0    = 64,
    .bNumConfigurations = 1,
    .confs = (USBDescConfig[]) {
        {
            .bNumInterfaces      = 1,
            .bConfigurationValue = 1,
            .iConfiguration      = STRING_CONFIG,
            .bmAttributes        = USB_CFG_ATT_ONE | USB_CFG_ATT_SELFPOWER,
            .bMaxPower           = 0x32,
            .nif = 1,
            .ifs = &desc_iface_eem_full,
        },
    },
};

static const USBDescDevice desc_device_eem_high = {
    .bcdUSB             = 0x0200,
    .bDeviceClass       = 0,
    .bMaxPacketSize0    = 64,
    .bNumConfigurations = 1,
    .confs = (USBDescConfig[]) {
        {
            .bNumInterfaces      = 1,
            .bConfigurationValue = 1,
            .iConfiguration      = STRING_CONFIG,
            .bmAttributes        = USB_CFG_ATT_ONE | USB_CFG_ATT_SELFPOWER,
            .bMaxPower           = 0x32,
            .nif = 1,
            .ifs = &desc_iface_eem_high,
        },
    },
};

struct USBEEMState {
    USBDevice dev;

    /* Hôte -> réseau (bulk OUT) : flux EEM accumulé */
    uint32_t out_len;
    uint8_t out_buf[EEM_BUF_SIZE];

    /* Réseau -> hôte (bulk IN) : un paquet EEM en attente */
    uint32_t in_ptr, in_len;
    uint8_t in_buf[2 + EEM_MAX_FRAME + EEM_FCS_LEN + 2];

    /* Echo Response en attente (prioritaire sur les données) */
    uint32_t echo_ptr, echo_len;
    uint8_t echo_buf[2 + EEM_CMD_PARAM_MASK + 2];

    USBEndpoint *bulk_in;
    NICState *nic;
    NICConf conf;

    /* propriétés */
    uint16_t vendorid;
    uint16_t productid;
    bool tx_crc;        /* calculer le CRC vers l'hôte (sinon 0xdeadbeef) */
    bool debug;

    /* compteurs (debug) */
    uint64_t rx_frames, tx_frames, crc_errors, cmds;
};

#define TYPE_USB_EEM "usb-eem"
OBJECT_DECLARE_SIMPLE_TYPE(USBEEMState, USB_EEM)

#define EEM_DPRINTF(s, fmt, ...) do {                           \
        if ((s)->debug) {                                       \
            fprintf(stderr, "usb-eem: " fmt "\n", ## __VA_ARGS__); \
        }                                                       \
    } while (0)

static void usb_eem_desc_init(USBEEMState *s);

static void usb_eem_flush_in(USBEEMState *s)
{
    s->in_ptr = s->in_len = 0;
    if (s->nic) {
        qemu_flush_queued_packets(qemu_get_queue(s->nic));
    }
}

static void usb_eem_handle_reset(USBDevice *dev)
{
    USBEEMState *s = USB_EEM(dev);

    s->out_len = 0;
    s->echo_ptr = s->echo_len = 0;
    usb_eem_flush_in(s);
}

static void usb_eem_handle_control(USBDevice *dev, USBPacket *p,
               int request, int value, int index, int length, uint8_t *data)
{
    USBEEMState *s = USB_EEM(dev);
    int ret;

    ret = usb_desc_handle_control(dev, p, request, value, index, length, data);
    if (ret >= 0) {
        return;
    }
    /* EEM ne définit aucune requête de classe. */
    EEM_DPRINTF(s, "requete de controle refusee 0x%x val 0x%x idx 0x%x len %d",
                request, value, index, length);
    p->status = USB_RET_STALL;
}

/* Termine un paquet IN : pas de paquet court nécessaire si la longueur n'est
 * pas un multiple de wMaxPacketSize ; sinon on a ajouté un en-tête EEM nul. */
static void usb_eem_copy_in(USBPacket *p, uint8_t *buf,
                            uint32_t *ptr, uint32_t len)
{
    uint32_t n = len - *ptr;

    if (n > p->iov.size) {
        n = p->iov.size;
    }
    usb_packet_copy(p, buf + *ptr, n);
    *ptr += n;
}

static uint32_t usb_eem_pad_zlp(USBEEMState *s, uint8_t *buf, uint32_t len)
{
    unsigned mps = s->bulk_in && s->bulk_in->max_packet_size ?
                   s->bulk_in->max_packet_size : 64;

    if ((len % mps) == 0) {
        /* paquet EEM de longueur nulle : évite un ZLP USB (cf. Linux) */
        buf[len++] = 0;
        buf[len++] = 0;
    }
    return len;
}

static void usb_eem_handle_datain(USBEEMState *s, USBPacket *p)
{
    if (s->echo_len) {
        usb_eem_copy_in(p, s->echo_buf, &s->echo_ptr, s->echo_len);
        if (s->echo_ptr >= s->echo_len) {
            s->echo_ptr = s->echo_len = 0;
        }
        return;
    }
    if (!s->in_len) {
        p->status = USB_RET_NAK;
        return;
    }
    usb_eem_copy_in(p, s->in_buf, &s->in_ptr, s->in_len);
    if (s->in_ptr >= s->in_len) {
        usb_eem_flush_in(s);
    }
}

static void usb_eem_process_cmd(USBEEMState *s, uint16_t hdr,
                                const uint8_t *payload, uint32_t plen)
{
    unsigned code = (hdr >> EEM_CMD_SHIFT) & EEM_CMD_MASK;

    s->cmds++;
    EEM_DPRINTF(s, "commande EEM code %u param 0x%x", code,
                hdr & EEM_CMD_PARAM_MASK);
    if (code == EEM_CMD_ECHO && !s->echo_len) {
        uint16_t rh = EEM_HDR_CMD | (EEM_CMD_ECHO_RESPONSE << EEM_CMD_SHIFT) |
                      (plen & EEM_CMD_PARAM_MASK);
        s->echo_buf[0] = rh & 0xff;
        s->echo_buf[1] = rh >> 8;
        memcpy(s->echo_buf + 2, payload, plen);
        s->echo_len = usb_eem_pad_zlp(s, s->echo_buf, 2 + plen);
        s->echo_ptr = 0;
        usb_wakeup(s->bulk_in, 0);
    }
    /* Echo Response, Suspend/Response/Response-Complete hints, Tickle :
     * rien à faire côté périphérique. */
}

/* Découpe le flux EEM accumulé ; garde les octets d'un paquet incomplet. */
static void usb_eem_parse_out(USBEEMState *s)
{
    uint32_t pos = 0;

    while (s->out_len - pos >= 2) {
        uint8_t *h = s->out_buf + pos;
        uint16_t hdr = h[0] | (h[1] << 8);

        if (hdr & EEM_HDR_CMD) {
            unsigned code = (hdr >> EEM_CMD_SHIFT) & EEM_CMD_MASK;
            uint32_t plen = 0;

            if (code == EEM_CMD_ECHO || code == EEM_CMD_ECHO_RESPONSE) {
                plen = hdr & EEM_CMD_PARAM_MASK;
            }
            if (s->out_len - pos < 2 + plen) {
                break;
            }
            usb_eem_process_cmd(s, hdr, h + 2, plen);
            pos += 2 + plen;
            continue;
        }

        uint32_t len = hdr & EEM_LEN_MASK;
        if (len == 0) {             /* paquet EEM nul (bourrage) */
            pos += 2;
            continue;
        }
        if (s->out_len - pos < 2 + len) {
            break;
        }
        if (len > EEM_FCS_LEN) {
            const uint8_t *frame = h + 2;
            uint32_t flen = len - EEM_FCS_LEN;
            uint32_t crc = ldl_le_p(frame + flen);

            if (hdr & EEM_HDR_CRC) {
                uint32_t calc = crc32(0, frame, flen);
                if (calc != crc) {
                    s->crc_errors++;
                    EEM_DPRINTF(s, "CRC faux (recu %08x calcule %08x), "
                                "trame transmise quand meme", crc, calc);
                }
            }
            s->tx_frames++;
            EEM_DPRINTF(s, "hote->reseau trame %u octets", flen);
            if (s->nic) {
                qemu_send_packet(qemu_get_queue(s->nic), frame, flen);
            }
        }
        pos += 2 + len;
    }

    if (pos) {
        s->out_len -= pos;
        memmove(s->out_buf, s->out_buf + pos, s->out_len);
    }
}

static void usb_eem_handle_dataout(USBEEMState *s, USBPacket *p)
{
    size_t size = p->iov.size;

    while (size) {
        size_t room = sizeof(s->out_buf) - s->out_len;
        size_t n = MIN(room, size);

        if (n == 0) {
            /* flux incohérent : on repart de zéro */
            EEM_DPRINTF(s, "tampon OUT plein, resynchronisation");
            s->out_len = 0;
            continue;
        }
        usb_packet_copy(p, s->out_buf + s->out_len, n);
        s->out_len += n;
        size -= n;
        usb_eem_parse_out(s);
    }
}

static void usb_eem_handle_data(USBDevice *dev, USBPacket *p)
{
    USBEEMState *s = USB_EEM(dev);

    if (p->pid == USB_TOKEN_IN && p->ep->nr == EEM_EP_IN) {
        usb_eem_handle_datain(s, p);
    } else if (p->pid == USB_TOKEN_OUT && p->ep->nr == EEM_EP_OUT) {
        usb_eem_handle_dataout(s, p);
    } else {
        fprintf(stderr, "usb-eem: transaction refusee pid 0x%x ep %d len %zu\n",
                p->pid, p->ep->nr, p->iov.size);
        p->status = USB_RET_STALL;
    }
}

static bool usb_eem_can_receive(NetClientState *nc)
{
    USBEEMState *s = qemu_get_nic_opaque(nc);

    return s->dev.config && s->in_len == 0;
}

static ssize_t usb_eem_receive(NetClientState *nc, const uint8_t *buf,
                               size_t size)
{
    USBEEMState *s = qemu_get_nic_opaque(nc);
    uint32_t len, crc;
    uint16_t hdr;

    if (!s->dev.config) {
        return -1;                  /* pas encore configuré : on jette */
    }
    if (size > EEM_MAX_FRAME) {
        return -1;
    }
    if (s->in_len) {
        return 0;                   /* occupé : la file réseau garde la trame */
    }

    len = size + EEM_FCS_LEN;
    hdr = len & EEM_LEN_MASK;
    if (s->tx_crc) {
        hdr |= EEM_HDR_CRC;
        crc = crc32(0, buf, size);
    } else {
        crc = EEM_CRC_SENTINEL;
    }
    s->in_buf[0] = hdr & 0xff;
    s->in_buf[1] = hdr >> 8;
    memcpy(s->in_buf + 2, buf, size);
    /* CRC calculé : petit-boutiste ; sentinelle : octets DE AD BE EF
     * (même convention que cdc_eem/f_eem de Linux). */
    if (s->tx_crc) {
        stl_le_p(s->in_buf + 2 + size, crc);
    } else {
        stl_be_p(s->in_buf + 2 + size, crc);
    }
    s->in_len = usb_eem_pad_zlp(s, s->in_buf, 2 + len);
    s->in_ptr = 0;
    s->rx_frames++;
    EEM_DPRINTF(s, "reseau->hote trame %zu octets", size);
    usb_wakeup(s->bulk_in, 0);
    return size;
}

static void usb_eem_cleanup(NetClientState *nc)
{
    USBEEMState *s = qemu_get_nic_opaque(nc);

    s->nic = NULL;
}

static NetClientInfo net_usb_eem_info = {
    .type = NET_CLIENT_DRIVER_NIC,
    .size = sizeof(NICState),
    .can_receive = usb_eem_can_receive,
    .receive = usb_eem_receive,
    .cleanup = usb_eem_cleanup,
};

/* Descripteur modifiable (VID/PID réglables par propriétés). */
static void usb_eem_desc_init(USBEEMState *s)
{
    USBDesc *d = g_new0(USBDesc, 1);

    d->id.idVendor = s->vendorid;
    d->id.idProduct = s->productid;
    d->id.bcdDevice = 0x0100;
    d->id.iManufacturer = STRING_MANUFACTURER;
    d->id.iProduct = STRING_PRODUCT;
    d->id.iSerialNumber = STRING_SERIALNUMBER;
    d->full = &desc_device_eem_full;
    d->high = &desc_device_eem_high;
    d->str = usb_eem_stringtable;
    s->dev.usb_desc = d;
}

static void usb_eem_realize(USBDevice *dev, Error **errp)
{
    USBEEMState *s = USB_EEM(dev);

    usb_eem_desc_init(s);
    usb_desc_create_serial(dev);
    usb_desc_init(dev);

    s->bulk_in = usb_ep_get(dev, USB_TOKEN_IN, EEM_EP_IN);

    qemu_macaddr_default_if_unset(&s->conf.macaddr);
    s->nic = qemu_new_nic(&net_usb_eem_info, &s->conf,
                          object_get_typename(OBJECT(s)), s->dev.qdev.id,
                          &s->dev.qdev.mem_reentrancy_guard, s);
    qemu_format_nic_info_str(qemu_get_queue(s->nic), s->conf.macaddr.a);
}

static void usb_eem_unrealize(USBDevice *dev)
{
    USBEEMState *s = USB_EEM(dev);

    qemu_del_nic(s->nic);
    g_free((void *)s->dev.usb_desc);
    s->dev.usb_desc = NULL;
}

static const VMStateDescription vmstate_usb_eem = {
    .name = "usb-eem",
    .unmigratable = 1,
};

static Property usb_eem_properties[] = {
    DEFINE_NIC_PROPERTIES(USBEEMState, conf),
    DEFINE_PROP_UINT16("vendorid", USBEEMState, vendorid, EEM_VENDOR_NUM),
    DEFINE_PROP_UINT16("productid", USBEEMState, productid, EEM_PRODUCT_NUM),
    DEFINE_PROP_BOOL("crc", USBEEMState, tx_crc, false),
    DEFINE_PROP_BOOL("debug", USBEEMState, debug, false),
    DEFINE_PROP_END_OF_LIST(),
};

static void usb_eem_class_initfn(ObjectClass *klass, void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);
    USBDeviceClass *uc = USB_DEVICE_CLASS(klass);

    uc->realize        = usb_eem_realize;
    uc->unrealize      = usb_eem_unrealize;
    uc->product_desc   = "QEMU USB CDC-EEM";
    uc->handle_attach  = usb_desc_attach;   /* choisit le descripteur haute vitesse (512) au branchement */
    uc->handle_reset   = usb_eem_handle_reset;
    uc->handle_control = usb_eem_handle_control;
    uc->handle_data    = usb_eem_handle_data;
    set_bit(DEVICE_CATEGORY_NETWORK, dc->categories);
    dc->desc = "USB CDC Ethernet Emulation Model (EEM)";
    dc->fw_name = "network";
    dc->vmsd = &vmstate_usb_eem;
    device_class_set_props(dc, usb_eem_properties);
}

static const TypeInfo usb_eem_info = {
    .name          = TYPE_USB_EEM,
    .parent        = TYPE_USB_DEVICE,
    .instance_size = sizeof(USBEEMState),
    .class_init    = usb_eem_class_initfn,
};

static void usb_eem_register_types(void)
{
    type_register_static(&usb_eem_info);
}

type_init(usb_eem_register_types)
