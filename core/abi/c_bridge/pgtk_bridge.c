// Bloodmacs Native Linux PGTK Bridge (GTK3 + GDK3 + Cairo + Pango + PangoCairo + HarfBuzz + GdkPixbuf + Fontconfig)
// Uses official system <gtk/gtk.h>, <gdk/gdk.h>, <pango/pangocairo.h>, and <fontconfig/fontconfig.h>
// headers for ABI-exact struct layouts (ZERO hardcoded GdkEvent* byte offsets!) while loading all
// libraries lazily via dlopen() ONLY when launching a graphical frame or querying Fontconfig so
// --batch and -nw pay zero GTK3 startup time and zero extra RAM.

#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <gtk/gtk.h>
#include <gdk/gdk.h>
#include <gdk/gdkkeysyms.h>
#include <pango/pangocairo.h>
#include <fontconfig/fontconfig.h>

// Event types returned to Blood `cli.gui_loop`
#define BM_PGTK_EV_NONE           0
#define BM_PGTK_EV_KEY            1
#define BM_PGTK_EV_TEXT           2
#define BM_PGTK_EV_RESIZE         3
#define BM_PGTK_EV_CLOSE          4
#define BM_PGTK_EV_BUTTON_PRESS   5
#define BM_PGTK_EV_BUTTON_RELEASE 6
#define BM_PGTK_EV_MOTION         7
#define BM_PGTK_EV_SCROLL         8
#define BM_PGTK_EV_FOCUS_IN       9
#define BM_PGTK_EV_FOCUS_OUT      10

// Style bitflags for `bm_abi_pgtk_draw_text`
#define BM_STYLE_BOLD          1u
#define BM_STYLE_ITALIC        2u
#define BM_STYLE_UNDERLINE     4u
#define BM_STYLE_STRIKE        8u
#define BM_STYLE_INVERSE       16u
#define BM_STYLE_HAS_BG        32u

#define BM_PGTK_MAX_FRAMES     64
#define BM_PGTK_EV_QUEUE_CAP   256
#define BM_PGTK_PING_THROTTLE_MS 50

typedef struct {
    int32_t kind;
    int32_t win_id;
    int64_t a;
    int64_t b;
    int64_t c;
    int64_t d;
    uint32_t text_len;
    uint8_t text[64];
} BmPgtkEvent;

typedef struct {
    int alive;
    int32_t id;
    int32_t parent_id;
    GtkWidget *window;
    GtkWidget *darea;
    GtkIMContext *im_ctx;
    cairo_surface_t *surface;
    cairo_t *cr;
    PangoFontDescription *font_desc;
    PangoLayout *layout;
    int32_t surface_recreated;
    int32_t width_px;
    int32_t height_px;
    int32_t surf_w;
    int32_t surf_h;
    int32_t surf_scale;
    int32_t char_w;
    int32_t char_h;
    int32_t ascent;
    int32_t scale;
    int32_t focused;
    int32_t visible;
    int32_t close_requested;
    int32_t im_cursor_x;
    int32_t im_cursor_y;
    int32_t im_cursor_w;
    int32_t im_cursor_h;
    int32_t im_cursor_valid;
} BmPgtkFrame;

// Dynamic function table loaded lazily via dlopen(); all fields prefixed with `p_`
// so there are zero macro/symbol collisions with official GTK/GDK/Cairo/Pango/GLib headers
// and zero direct DT_NEEDED library dependencies.
typedef struct {
    int loaded;
    int initialized;
    int is_wayland;
    void *h_gtk;
    void *h_gdk;
    void *h_cairo;
    void *h_pango;
    void *h_pangocairo;
    void *h_gobj;
    void *h_glib;
    void *h_pixbuf;

    // GTK3
    gboolean (*p_gtk_init_check)(int *argc, char ***argv);
    GtkWidget *(*p_gtk_window_new)(GtkWindowType type);
    void (*p_gtk_window_set_title)(GtkWindow *w, const gchar *title);
    void (*p_gtk_window_set_default_size)(GtkWindow *w, gint w_px, gint h_px);
    void (*p_gtk_window_resize)(GtkWindow *w, gint w_px, gint h_px);
    void (*p_gtk_window_move)(GtkWindow *w, gint x, gint y);
    void (*p_gtk_window_present)(GtkWindow *w);
    void (*p_gtk_window_set_decorated)(GtkWindow *w, gboolean setting);
    void (*p_gtk_window_set_accept_focus)(GtkWindow *w, gboolean setting);
    void (*p_gtk_window_set_transient_for)(GtkWindow *w, GtkWindow *parent);
    void (*p_gtk_window_set_skip_taskbar_hint)(GtkWindow *w, gboolean setting);
    void (*p_gtk_window_set_skip_pager_hint)(GtkWindow *w, gboolean setting);
    GtkWidget *(*p_gtk_drawing_area_new)(void);
    void (*p_gtk_container_add)(GtkContainer *container, GtkWidget *widget);
    void (*p_gtk_widget_show_all)(GtkWidget *widget);
    void (*p_gtk_widget_hide)(GtkWidget *widget);
    void (*p_gtk_widget_destroy)(GtkWidget *widget);
    void (*p_gtk_widget_set_can_focus)(GtkWidget *widget, gboolean can_focus);
    void (*p_gtk_widget_grab_focus)(GtkWidget *widget);
    void (*p_gtk_widget_add_events)(GtkWidget *widget, gint events);
    void (*p_gtk_widget_queue_draw)(GtkWidget *widget);
    void (*p_gtk_widget_queue_draw_area)(GtkWidget *widget, gint x, gint y, gint width, gint height);
    gint (*p_gtk_widget_get_allocated_width)(GtkWidget *widget);
    gint (*p_gtk_widget_get_allocated_height)(GtkWidget *widget);
    gint (*p_gtk_widget_get_scale_factor)(GtkWidget *widget);
    GdkWindow *(*p_gtk_widget_get_window)(GtkWidget *widget);
    PangoContext *(*p_gtk_widget_get_pango_context)(GtkWidget *widget);
    GtkIMContext *(*p_gtk_im_multicontext_new)(void);
    void (*p_gtk_im_context_set_client_window)(GtkIMContext *ctx, GdkWindow *win);
    void (*p_gtk_im_context_focus_in)(GtkIMContext *ctx);
    void (*p_gtk_im_context_focus_out)(GtkIMContext *ctx);
    void (*p_gtk_im_context_reset)(GtkIMContext *ctx);
    void (*p_gtk_im_context_set_cursor_location)(GtkIMContext *ctx, const GdkRectangle *area);
    void (*p_gtk_im_context_set_use_preedit)(GtkIMContext *ctx, gboolean use_preedit);
    gboolean (*p_gtk_im_context_filter_keypress)(GtkIMContext *ctx, GdkEventKey *ev);
    GtkClipboard *(*p_gtk_clipboard_get)(GdkAtom selection);
    void (*p_gtk_clipboard_set_text)(GtkClipboard *cb, const gchar *text, gint len);
    gchar *(*p_gtk_clipboard_wait_for_text)(GtkClipboard *cb);
    void (*p_gtk_clipboard_clear)(GtkClipboard *cb);

    // GDK3
    GdkDisplay *(*p_gdk_display_get_default)(void);
    const gchar *(*p_gdk_display_get_name)(GdkDisplay *d);
    void (*p_gdk_display_flush)(GdkDisplay *d);
    GdkMonitor *(*p_gdk_display_get_primary_monitor)(GdkDisplay *d);
    GdkMonitor *(*p_gdk_display_get_monitor)(GdkDisplay *d, int num);
    void (*p_gdk_monitor_get_geometry)(GdkMonitor *m, GdkRectangle *rect);
    int (*p_gdk_monitor_get_scale_factor)(GdkMonitor *m);
    GdkAtom (*p_gdk_atom_intern_static_string)(const gchar *str);
    guint32 (*p_gdk_keyval_to_unicode)(guint keyval);
    void (*p_gdk_cairo_set_source_pixbuf)(cairo_t *cr, const GdkPixbuf *pixbuf, gdouble x, gdouble y);

    // GObject / GLib
    gulong (*p_g_signal_connect_data)(gpointer inst, const gchar *sig, GCallback cb, gpointer data, GClosureNotify destroy, GConnectFlags flags);
    void (*p_g_object_unref)(gpointer obj);
    const gchar *(*p_g_type_name)(GType type);
    void (*p_g_free)(gpointer ptr);
    GMainContext *(*p_g_main_context_default)(void);
    gboolean (*p_g_main_context_iteration)(GMainContext *ctx, gboolean may_block);
    gboolean (*p_g_main_context_pending)(GMainContext *ctx);
    gboolean (*p_g_main_context_acquire)(GMainContext *ctx);
    void (*p_g_main_context_release)(GMainContext *ctx);
    gboolean (*p_g_main_context_prepare)(GMainContext *ctx, gint *priority);
    gint (*p_g_main_context_query)(GMainContext *ctx, gint max_priority, gint *timeout_, GPollFD *fds, gint n_fds);
    gboolean (*p_g_main_context_check)(GMainContext *ctx, gint max_priority, GPollFD *fds, gint n_fds);
    void (*p_g_main_context_dispatch)(GMainContext *ctx);

    // Cairo
    cairo_surface_t *(*p_cairo_image_surface_create)(cairo_format_t format, int w, int h);
    cairo_surface_t *(*p_cairo_image_surface_create_for_data)(unsigned char *data, cairo_format_t format, int w, int h, int stride);
    int (*p_cairo_format_stride_for_width)(cairo_format_t format, int width);
    void (*p_cairo_surface_set_device_scale)(cairo_surface_t *surf, double x_scale, double y_scale);
    void (*p_cairo_surface_mark_dirty)(cairo_surface_t *surf);
    void (*p_cairo_surface_destroy)(cairo_surface_t *surf);
    cairo_t *(*p_cairo_create)(cairo_surface_t *surf);
    void (*p_cairo_destroy)(cairo_t *cr);
    void (*p_cairo_set_source_rgb)(cairo_t *cr, double r, double g, double b);
    void (*p_cairo_set_source_rgba)(cairo_t *cr, double r, double g, double b, double a);
    void (*p_cairo_set_source_surface)(cairo_t *cr, cairo_surface_t *surf, double x, double y);
    void (*p_cairo_mask_surface)(cairo_t *cr, cairo_surface_t *surf, double sx, double sy);
    void (*p_cairo_rectangle)(cairo_t *cr, double x, double y, double w, double h);
    void (*p_cairo_fill)(cairo_t *cr);
    void (*p_cairo_stroke)(cairo_t *cr);
    void (*p_cairo_set_line_width)(cairo_t *cr, double w);
    void (*p_cairo_paint)(cairo_t *cr);
    void (*p_cairo_move_to)(cairo_t *cr, double x, double y);
    void (*p_cairo_save)(cairo_t *cr);
    void (*p_cairo_restore)(cairo_t *cr);
    void (*p_cairo_clip)(cairo_t *cr);
    void (*p_cairo_scale)(cairo_t *cr, double sx, double sy);

    // Pango & PangoCairo (HarfBuzz shaping is built into Pango >= 1.44)
    PangoFontDescription *(*p_pango_font_description_from_string)(const char *str);
    void (*p_pango_font_description_free)(PangoFontDescription *desc);
    PangoFontMetrics *(*p_pango_context_get_metrics)(PangoContext *ctx, const PangoFontDescription *desc, PangoLanguage *lang);
    int (*p_pango_font_metrics_get_approximate_char_width)(PangoFontMetrics *m);
    int (*p_pango_font_metrics_get_ascent)(PangoFontMetrics *m);
    int (*p_pango_font_metrics_get_descent)(PangoFontMetrics *m);
    void (*p_pango_font_metrics_unref)(PangoFontMetrics *m);
    PangoLayout *(*p_pango_cairo_create_layout)(cairo_t *cr);
    void (*p_pango_cairo_update_layout)(cairo_t *cr, PangoLayout *layout);
    void (*p_pango_layout_set_font_description)(PangoLayout *layout, const PangoFontDescription *desc);
    void (*p_pango_layout_set_text)(PangoLayout *layout, const char *text, int len);
    void (*p_pango_layout_set_attributes)(PangoLayout *layout, PangoAttrList *attrs);
    void (*p_pango_layout_get_pixel_size)(PangoLayout *layout, int *width, int *height);
    void (*p_pango_cairo_show_layout)(cairo_t *cr, PangoLayout *layout);
    PangoAttrList *(*p_pango_attr_list_new)(void);
    void (*p_pango_attr_list_unref)(PangoAttrList *list);
    void (*p_pango_attr_list_insert)(PangoAttrList *list, PangoAttribute *attr);
    PangoAttribute *(*p_pango_attr_weight_new)(PangoWeight weight);
    PangoAttribute *(*p_pango_attr_style_new)(PangoStyle style);
    PangoAttribute *(*p_pango_attr_underline_new)(PangoUnderline underline);
    PangoAttribute *(*p_pango_attr_strikethrough_new)(gboolean strike);

    // GdkPixbuf (PNG/JPEG/GIF/SVG/WebP inline image decoding)
    GdkPixbufLoader *(*p_gdk_pixbuf_loader_new)(void);
    gboolean (*p_gdk_pixbuf_loader_write)(GdkPixbufLoader *loader, const guchar *buf, gsize count, GError **err);
    gboolean (*p_gdk_pixbuf_loader_close)(GdkPixbufLoader *loader, GError **err);
    GdkPixbuf *(*p_gdk_pixbuf_loader_get_pixbuf)(GdkPixbufLoader *loader);
    int (*p_gdk_pixbuf_get_width)(const GdkPixbuf *pb);
    int (*p_gdk_pixbuf_get_height)(const GdkPixbuf *pb);
} BmGtkApi;

static BmGtkApi G;
static BmPgtkFrame g_frames[BM_PGTK_MAX_FRAMES];
static int32_t g_next_frame_id = 1;
static BmPgtkEvent g_ev_queue[BM_PGTK_EV_QUEUE_CAP];
static uint32_t g_ev_head = 0;
static uint32_t g_ev_tail = 0;
static int32_t g_im_enabled = 1;
static int64_t g_last_pump_ms = 0;
static int g_in_pump = 0;

static int64_t monotonic_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000LL + (int64_t)(ts.tv_nsec / 1000000LL);
}

static short glib_events_to_poll(gushort ev) {
    short out = 0;
    if (ev & G_IO_IN) out |= POLLIN;
    if (ev & G_IO_OUT) out |= POLLOUT;
    if (ev & G_IO_PRI) out |= POLLPRI;
    if (ev & G_IO_ERR) out |= POLLERR;
    if (ev & G_IO_HUP) out |= POLLHUP;
    if (ev & G_IO_NVAL) out |= POLLNVAL;
    return out;
}

static gushort poll_revents_to_glib(short rev) {
    gushort out = 0;
    if (rev & POLLIN) out |= G_IO_IN;
    if (rev & POLLOUT) out |= G_IO_OUT;
    if (rev & POLLPRI) out |= G_IO_PRI;
    if (rev & POLLERR) out |= G_IO_ERR;
    if (rev & POLLHUP) out |= G_IO_HUP;
    if (rev & POLLNVAL) out |= G_IO_NVAL;
    return out;
}

static void push_event(const BmPgtkEvent *ev) {
    uint32_t next = (g_ev_tail + 1u) % BM_PGTK_EV_QUEUE_CAP;
    if (next == g_ev_head) {
        g_ev_head = (g_ev_head + 1u) % BM_PGTK_EV_QUEUE_CAP;
    }
    g_ev_queue[g_ev_tail] = *ev;
    g_ev_tail = next;
}

static BmPgtkFrame *find_frame(int32_t win_id) {
    if (win_id <= 0) return NULL;
    for (int i = 0; i < BM_PGTK_MAX_FRAMES; i++) {
        if (g_frames[i].alive && g_frames[i].id == win_id) {
            return &g_frames[i];
        }
    }
    return NULL;
}

static int32_t query_frame_scale(BmPgtkFrame *f) {
    int realized = 0;
    if (f && f->window && G.p_gtk_widget_get_window) {
        realized = G.p_gtk_widget_get_window(f->window) != NULL;
    }
    if (f && G.p_gtk_widget_get_scale_factor) {
        GtkWidget *w = f->darea ? f->darea : f->window;
        if (w) {
            gint s = G.p_gtk_widget_get_scale_factor(w);
            if (s >= 1 && s <= 4) {
                if (realized || s > 1) return (int32_t)s;
            }
        }
    }
    if (G.p_gdk_display_get_default && G.p_gdk_monitor_get_scale_factor) {
        GdkDisplay *disp = G.p_gdk_display_get_default();
        if (disp) {
            GdkMonitor *mon = G.p_gdk_display_get_primary_monitor
                ? G.p_gdk_display_get_primary_monitor(disp)
                : NULL;
            if (!mon && G.p_gdk_display_get_monitor) {
                mon = G.p_gdk_display_get_monitor(disp, 0);
            }
            if (mon) {
                int ms = G.p_gdk_monitor_get_scale_factor(mon);
                if (ms >= 1 && ms <= 4) return (int32_t)ms;
            }
        }
    }
    return 1;
}

static void refresh_font_metrics(BmPgtkFrame *f) {
    if (!f || !f->darea || !f->font_desc || !G.p_gtk_widget_get_pango_context) return;
    PangoContext *pctx = G.p_gtk_widget_get_pango_context(f->darea);
    if (!pctx) return;
    PangoFontMetrics *m = G.p_pango_context_get_metrics(pctx, f->font_desc, NULL);
    if (!m) return;
    int raw_cw = G.p_pango_font_metrics_get_approximate_char_width(m);
    int raw_asc = G.p_pango_font_metrics_get_ascent(m);
    int raw_desc = G.p_pango_font_metrics_get_descent(m);
    G.p_pango_font_metrics_unref(m);

    int cw = (raw_cw + PANGO_SCALE / 2) / PANGO_SCALE;
    int asc = (raw_asc + PANGO_SCALE - 1) / PANGO_SCALE;
    int desc = (raw_desc + PANGO_SCALE - 1) / PANGO_SCALE;
    if (cw < 4) cw = 8;
    int ch = asc + desc;
    if (ch < 8) ch = 16;
    f->char_w = cw;
    f->char_h = ch;
    f->ascent = asc > 0 ? asc : (ch - 3);
}

static void ensure_surface(BmPgtkFrame *f) {
    if (!f || !f->alive) return;
    int w = f->width_px > 0 ? f->width_px : 800;
    int h = f->height_px > 0 ? f->height_px : 600;
    int scale = (f->scale >= 1 && f->scale <= 4) ? f->scale : 1;
    // If Cairo lacks device-scale support, keep physical 1x so coordinates never half-size
    if (!G.p_cairo_surface_set_device_scale) {
        scale = 1;
    }
    if (f->surface && f->surf_w == w && f->surf_h == h && f->surf_scale == scale) return;

    if (f->cr) {
        G.p_cairo_destroy(f->cr);
        f->cr = NULL;
    }
    if (f->layout) {
        G.p_g_object_unref(f->layout);
        f->layout = NULL;
    }
    if (f->surface) {
        G.p_cairo_surface_destroy(f->surface);
        f->surface = NULL;
    }

    int phys_w = w * scale;
    int phys_h = h * scale;
    if (phys_w < 1) phys_w = 1;
    if (phys_h < 1) phys_h = 1;

    f->surface = G.p_cairo_image_surface_create(CAIRO_FORMAT_ARGB32, phys_w, phys_h);
    f->surf_w = w;
    f->surf_h = h;
    f->surf_scale = scale;
    f->surface_recreated = 1;
    if (f->surface) {
        if (G.p_cairo_surface_set_device_scale && scale > 1) {
            G.p_cairo_surface_set_device_scale(f->surface, (double)scale, (double)scale);
        }
        cairo_t *c = G.p_cairo_create(f->surface);
        if (c) {
            G.p_cairo_set_source_rgb(c, 0.11, 0.12, 0.15);
            G.p_cairo_paint(c);
            G.p_cairo_destroy(c);
        }
    }
}

static void flush_display(void) {
    if (G.p_gdk_display_get_default && G.p_gdk_display_flush) {
        GdkDisplay *disp = G.p_gdk_display_get_default();
        if (disp) G.p_gdk_display_flush(disp);
    }
}

int32_t bm_abi_pgtk_pump_pending(int32_t max_iters);

static void maybe_pump_wayland_ping(void) {
    if (!G.initialized || g_in_pump) return;
    int64_t now = monotonic_ms();
    if (now - g_last_pump_ms >= BM_PGTK_PING_THROTTLE_MS) {
        (void)bm_abi_pgtk_pump_pending(16);
    }
}

// --- GTK3 Signal Callbacks (100% Official Header Types, ZERO Raw Byte Offsets) ---

static gboolean on_draw_cb(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return FALSE;
    if (f->surface) {
        G.p_cairo_set_source_surface(cr, f->surface, 0.0, 0.0);
        G.p_cairo_paint(cr);
    } else {
        G.p_cairo_set_source_rgb(cr, 0.11, 0.12, 0.15);
        G.p_cairo_paint(cr);
    }
    return FALSE;
}

static void on_realize_cb(GtkWidget *widget, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return;
    if (f->im_ctx && G.p_gtk_im_context_set_client_window && G.p_gtk_widget_get_window) {
        GdkWindow *gw = G.p_gtk_widget_get_window(f->window);
        if (gw) G.p_gtk_im_context_set_client_window(f->im_ctx, gw);
    }
    int32_t sc = query_frame_scale(f);
    if (sc != f->scale) {
        f->scale = sc;
        ensure_surface(f);
    }
    refresh_font_metrics(f);
}

static void on_scale_factor_notify_cb(GObject *obj, GParamSpec *pspec, gpointer user_data) {
    (void)obj;
    (void)pspec;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return;
    int32_t sc = query_frame_scale(f);
    if (sc >= 1 && sc != f->scale) {
        f->scale = sc;
        ensure_surface(f);
        if (f->darea) G.p_gtk_widget_queue_draw(f->darea);
        BmPgtkEvent ev;
        memset(&ev, 0, sizeof(ev));
        ev.kind = BM_PGTK_EV_RESIZE;
        ev.win_id = f->id;
        ev.a = f->width_px;
        ev.b = f->height_px;
        ev.c = f->char_w > 0 ? (f->width_px / f->char_w) : 80;
        ev.d = f->char_h > 0 ? (f->height_px / f->char_h) : 24;
        push_event(&ev);
    }
}

static gboolean on_configure_cb(GtkWidget *widget, GdkEventConfigure *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    int32_t w = ev->width;
    int32_t h = ev->height;
    int32_t sc = query_frame_scale(f);
    int scale_changed = (sc >= 1 && sc != f->scale);
    if (scale_changed) f->scale = sc;
    if (w > 0 && h > 0 && (w != f->width_px || h != f->height_px || scale_changed)) {
        f->width_px = w;
        f->height_px = h;
        ensure_surface(f);
        BmPgtkEvent out_ev;
        memset(&out_ev, 0, sizeof(out_ev));
        out_ev.kind = BM_PGTK_EV_RESIZE;
        out_ev.win_id = f->id;
        out_ev.a = w;
        out_ev.b = h;
        out_ev.c = f->char_w > 0 ? (w / f->char_w) : 80;
        out_ev.d = f->char_h > 0 ? (h / f->char_h) : 24;
        push_event(&out_ev);
    }
    return FALSE;
}

static gboolean on_delete_cb(GtkWidget *widget, GdkEvent *ev, gpointer user_data) {
    (void)widget;
    (void)ev;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return FALSE;
    f->close_requested = 1;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_CLOSE;
    out_ev.win_id = f->id;
    push_event(&out_ev);
    // Return TRUE so Bloodmacs controls frame destruction cleanly
    return TRUE;
}

static void on_im_commit_cb(GtkIMContext *ctx, const gchar *str, gpointer user_data) {
    (void)ctx;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !str || !str[0]) return;
    size_t len = strlen(str);
    if (len > 63) {
        // Walk back to a valid UTF-8 codepoint boundary so we never bisect multibyte chars
        len = 63;
        while (len > 0 && (((unsigned char)str[len]) & 0xC0u) == 0x80u) {
            len--;
        }
        if (len == 0) return;
    }
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_TEXT;
    out_ev.win_id = f->id;
    out_ev.text_len = (uint32_t)len;
    memcpy(out_ev.text, str, len);
    push_event(&out_ev);
}

static gboolean on_key_press_cb(GtkWidget *widget, GdkEventKey *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;

    guint state = ev->state;
    guint keyval = ev->keyval;
    guint16 hwcode = ev->hardware_keycode;

    // Ignore pure modifier keysyms (Shift/Control/Alt/Super/Hyper/Meta/CapsLock)
    if (keyval >= GDK_KEY_Shift_L && keyval <= GDK_KEY_Hyper_R) {
        return FALSE;
    }

    // Let GtkIMContext filter all non-Control/Meta/Super keys (handles dead keys & active IME preedit,
    // including Backspace/Return/Escape during composition) when `pgtk-use-im-context` is enabled.
    guint cmd_mods = GDK_CONTROL_MASK | GDK_MOD1_MASK | GDK_SUPER_MASK | GDK_HYPER_MASK | GDK_META_MASK;
    int has_cmd_mod = (state & cmd_mods) != 0;
    if (g_im_enabled && !has_cmd_mod && f->im_ctx && G.p_gtk_im_context_filter_keypress) {
        if (G.p_gtk_im_context_filter_keypress(f->im_ctx, ev)) {
            return TRUE;
        }
    }

    guint32 uni = G.p_gdk_keyval_to_unicode ? G.p_gdk_keyval_to_unicode(keyval) : 0u;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_KEY;
    out_ev.win_id = f->id;
    out_ev.a = (int64_t)keyval;
    out_ev.b = (int64_t)state;
    out_ev.c = (int64_t)uni;
    out_ev.d = (int64_t)hwcode;
    push_event(&out_ev);
    return TRUE;
}

static gboolean on_key_release_cb(GtkWidget *widget, GdkEventKey *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    if (g_im_enabled && f->im_ctx && G.p_gtk_im_context_filter_keypress) {
        (void)G.p_gtk_im_context_filter_keypress(f->im_ctx, ev);
    }
    return FALSE;
}

static gboolean on_button_press_cb(GtkWidget *widget, GdkEventButton *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_BUTTON_PRESS;
    out_ev.win_id = f->id;
    out_ev.a = (int64_t)ev->button;
    out_ev.b = (int64_t)ev->state;
    out_ev.c = (int64_t)ev->x;
    out_ev.d = (int64_t)ev->y;
    push_event(&out_ev);
    return TRUE;
}

static gboolean on_button_release_cb(GtkWidget *widget, GdkEventButton *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_BUTTON_RELEASE;
    out_ev.win_id = f->id;
    out_ev.a = (int64_t)ev->button;
    out_ev.b = (int64_t)ev->state;
    out_ev.c = (int64_t)ev->x;
    out_ev.d = (int64_t)ev->y;
    push_event(&out_ev);
    return TRUE;
}

static gboolean on_motion_cb(GtkWidget *widget, GdkEventMotion *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_MOTION;
    out_ev.win_id = f->id;
    out_ev.a = (int64_t)ev->state;
    out_ev.b = 0;
    out_ev.c = (int64_t)ev->x;
    out_ev.d = (int64_t)ev->y;
    push_event(&out_ev);
    return FALSE;
}

static gboolean on_scroll_cb(GtkWidget *widget, GdkEventScroll *ev, gpointer user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev) return FALSE;
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_SCROLL;
    out_ev.win_id = f->id;
    out_ev.a = (int64_t)ev->direction;
    out_ev.b = (int64_t)ev->state;
    out_ev.c = (int64_t)(ev->delta_x * 100.0);
    out_ev.d = (int64_t)(ev->delta_y * 100.0);
    push_event(&out_ev);
    return TRUE;
}

static gboolean on_focus_in_cb(GtkWidget *widget, GdkEventFocus *ev, gpointer user_data) {
    (void)widget;
    (void)ev;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return FALSE;
    f->focused = 1;
    if (f->im_ctx && G.p_gtk_im_context_focus_in) {
        G.p_gtk_im_context_focus_in(f->im_ctx);
    }
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_FOCUS_IN;
    out_ev.win_id = f->id;
    push_event(&out_ev);
    return FALSE;
}

static gboolean on_focus_out_cb(GtkWidget *widget, GdkEventFocus *ev, gpointer user_data) {
    (void)widget;
    (void)ev;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return FALSE;
    f->focused = 0;
    if (f->im_ctx) {
        if (G.p_gtk_im_context_focus_out) {
            G.p_gtk_im_context_focus_out(f->im_ctx);
        }
        if (G.p_gtk_im_context_reset) {
            G.p_gtk_im_context_reset(f->im_ctx);
        }
    }
    BmPgtkEvent out_ev;
    memset(&out_ev, 0, sizeof(out_ev));
    out_ev.kind = BM_PGTK_EV_FOCUS_OUT;
    out_ev.win_id = f->id;
    push_event(&out_ev);
    return FALSE;
}

// --- Public Blood FFI Entrypoints (`bm_abi_pgtk_*`) ---

#define LOAD_SYM(handle, field, name) \
    do { *(void **)(&G.field) = dlsym((handle), (name)); if (!G.field) return -2; } while (0)
#define LOAD_OPT(handle, field, name) \
    do { *(void **)(&G.field) = dlsym((handle), (name)); } while (0)

int32_t bm_abi_pgtk_init(void) {
    if (G.initialized) return 0;
    const char *wl = getenv("WAYLAND_DISPLAY");
    const char *x11 = getenv("DISPLAY");
    if ((!wl || !wl[0]) && (!x11 || !x11[0])) {
        return -1;
    }
    if (!G.loaded) {
        G.h_gtk = dlopen("libgtk-3.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_gtk) return -1;
        G.h_gdk = dlopen("libgdk-3.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_gdk) G.h_gdk = G.h_gtk;
        G.h_cairo = dlopen("libcairo.so.2", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_cairo) return -1;
        G.h_pango = dlopen("libpango-1.0.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_pango) return -1;
        G.h_pangocairo = dlopen("libpangocairo-1.0.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_pangocairo) return -1;
        G.h_gobj = dlopen("libgobject-2.0.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_gobj) G.h_gobj = G.h_gtk;
        G.h_glib = dlopen("libglib-2.0.so.0", RTLD_LAZY | RTLD_LOCAL);
        if (!G.h_glib) G.h_glib = G.h_gtk;
        G.h_pixbuf = dlopen("libgdk_pixbuf-2.0.so.0", RTLD_LAZY | RTLD_LOCAL);

        LOAD_SYM(G.h_gtk, p_gtk_init_check, "gtk_init_check");
        LOAD_SYM(G.h_gtk, p_gtk_window_new, "gtk_window_new");
        LOAD_SYM(G.h_gtk, p_gtk_window_set_title, "gtk_window_set_title");
        LOAD_SYM(G.h_gtk, p_gtk_window_set_default_size, "gtk_window_set_default_size");
        LOAD_SYM(G.h_gtk, p_gtk_window_resize, "gtk_window_resize");
        LOAD_SYM(G.h_gtk, p_gtk_window_move, "gtk_window_move");
        LOAD_SYM(G.h_gtk, p_gtk_window_present, "gtk_window_present");
        LOAD_SYM(G.h_gtk, p_gtk_window_set_decorated, "gtk_window_set_decorated");
        LOAD_SYM(G.h_gtk, p_gtk_window_set_accept_focus, "gtk_window_set_accept_focus");
        LOAD_SYM(G.h_gtk, p_gtk_window_set_transient_for, "gtk_window_set_transient_for");
        LOAD_OPT(G.h_gtk, p_gtk_window_set_skip_taskbar_hint, "gtk_window_set_skip_taskbar_hint");
        LOAD_OPT(G.h_gtk, p_gtk_window_set_skip_pager_hint, "gtk_window_set_skip_pager_hint");
        LOAD_SYM(G.h_gtk, p_gtk_drawing_area_new, "gtk_drawing_area_new");
        LOAD_SYM(G.h_gtk, p_gtk_container_add, "gtk_container_add");
        LOAD_SYM(G.h_gtk, p_gtk_widget_show_all, "gtk_widget_show_all");
        LOAD_SYM(G.h_gtk, p_gtk_widget_hide, "gtk_widget_hide");
        LOAD_SYM(G.h_gtk, p_gtk_widget_destroy, "gtk_widget_destroy");
        LOAD_SYM(G.h_gtk, p_gtk_widget_set_can_focus, "gtk_widget_set_can_focus");
        LOAD_SYM(G.h_gtk, p_gtk_widget_grab_focus, "gtk_widget_grab_focus");
        LOAD_SYM(G.h_gtk, p_gtk_widget_add_events, "gtk_widget_add_events");
        LOAD_SYM(G.h_gtk, p_gtk_widget_queue_draw, "gtk_widget_queue_draw");
        LOAD_OPT(G.h_gtk, p_gtk_widget_queue_draw_area, "gtk_widget_queue_draw_area");
        LOAD_SYM(G.h_gtk, p_gtk_widget_get_allocated_width, "gtk_widget_get_allocated_width");
        LOAD_SYM(G.h_gtk, p_gtk_widget_get_allocated_height, "gtk_widget_get_allocated_height");
        LOAD_OPT(G.h_gtk, p_gtk_widget_get_scale_factor, "gtk_widget_get_scale_factor");
        LOAD_SYM(G.h_gtk, p_gtk_widget_get_window, "gtk_widget_get_window");
        LOAD_SYM(G.h_gtk, p_gtk_widget_get_pango_context, "gtk_widget_get_pango_context");
        LOAD_OPT(G.h_gtk, p_gtk_im_multicontext_new, "gtk_im_multicontext_new");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_set_client_window, "gtk_im_context_set_client_window");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_focus_in, "gtk_im_context_focus_in");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_focus_out, "gtk_im_context_focus_out");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_reset, "gtk_im_context_reset");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_set_cursor_location, "gtk_im_context_set_cursor_location");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_set_use_preedit, "gtk_im_context_set_use_preedit");
        LOAD_OPT(G.h_gtk, p_gtk_im_context_filter_keypress, "gtk_im_context_filter_keypress");
        LOAD_OPT(G.h_gtk, p_gtk_clipboard_get, "gtk_clipboard_get");
        LOAD_OPT(G.h_gtk, p_gtk_clipboard_set_text, "gtk_clipboard_set_text");
        LOAD_OPT(G.h_gtk, p_gtk_clipboard_wait_for_text, "gtk_clipboard_wait_for_text");
        LOAD_OPT(G.h_gtk, p_gtk_clipboard_clear, "gtk_clipboard_clear");

        LOAD_SYM(G.h_gdk, p_gdk_display_get_default, "gdk_display_get_default");
        LOAD_OPT(G.h_gdk, p_gdk_display_get_name, "gdk_display_get_name");
        LOAD_OPT(G.h_gdk, p_gdk_display_flush, "gdk_display_flush");
        LOAD_OPT(G.h_gdk, p_gdk_display_get_primary_monitor, "gdk_display_get_primary_monitor");
        LOAD_OPT(G.h_gdk, p_gdk_display_get_monitor, "gdk_display_get_monitor");
        LOAD_OPT(G.h_gdk, p_gdk_monitor_get_geometry, "gdk_monitor_get_geometry");
        LOAD_OPT(G.h_gdk, p_gdk_monitor_get_scale_factor, "gdk_monitor_get_scale_factor");
        LOAD_OPT(G.h_gdk, p_gdk_atom_intern_static_string, "gdk_atom_intern_static_string");
        LOAD_OPT(G.h_gdk, p_gdk_keyval_to_unicode, "gdk_keyval_to_unicode");
        LOAD_OPT(G.h_gdk, p_gdk_cairo_set_source_pixbuf, "gdk_cairo_set_source_pixbuf");

        LOAD_SYM(G.h_gobj, p_g_signal_connect_data, "g_signal_connect_data");
        LOAD_SYM(G.h_gobj, p_g_object_unref, "g_object_unref");
        LOAD_OPT(G.h_gobj, p_g_type_name, "g_type_name");
        LOAD_SYM(G.h_glib, p_g_free, "g_free");
        LOAD_OPT(G.h_glib, p_g_main_context_default, "g_main_context_default");
        LOAD_SYM(G.h_glib, p_g_main_context_iteration, "g_main_context_iteration");
        LOAD_SYM(G.h_glib, p_g_main_context_pending, "g_main_context_pending");
        LOAD_OPT(G.h_glib, p_g_main_context_acquire, "g_main_context_acquire");
        LOAD_OPT(G.h_glib, p_g_main_context_release, "g_main_context_release");
        LOAD_OPT(G.h_glib, p_g_main_context_prepare, "g_main_context_prepare");
        LOAD_OPT(G.h_glib, p_g_main_context_query, "g_main_context_query");
        LOAD_OPT(G.h_glib, p_g_main_context_check, "g_main_context_check");
        LOAD_OPT(G.h_glib, p_g_main_context_dispatch, "g_main_context_dispatch");

        LOAD_SYM(G.h_cairo, p_cairo_image_surface_create, "cairo_image_surface_create");
        LOAD_OPT(G.h_cairo, p_cairo_image_surface_create_for_data, "cairo_image_surface_create_for_data");
        LOAD_OPT(G.h_cairo, p_cairo_format_stride_for_width, "cairo_format_stride_for_width");
        LOAD_OPT(G.h_cairo, p_cairo_surface_set_device_scale, "cairo_surface_set_device_scale");
        LOAD_OPT(G.h_cairo, p_cairo_surface_mark_dirty, "cairo_surface_mark_dirty");
        LOAD_SYM(G.h_cairo, p_cairo_surface_destroy, "cairo_surface_destroy");
        LOAD_SYM(G.h_cairo, p_cairo_create, "cairo_create");
        LOAD_SYM(G.h_cairo, p_cairo_destroy, "cairo_destroy");
        LOAD_SYM(G.h_cairo, p_cairo_set_source_rgb, "cairo_set_source_rgb");
        LOAD_SYM(G.h_cairo, p_cairo_set_source_rgba, "cairo_set_source_rgba");
        LOAD_SYM(G.h_cairo, p_cairo_set_source_surface, "cairo_set_source_surface");
        LOAD_OPT(G.h_cairo, p_cairo_mask_surface, "cairo_mask_surface");
        LOAD_SYM(G.h_cairo, p_cairo_rectangle, "cairo_rectangle");
        LOAD_SYM(G.h_cairo, p_cairo_fill, "cairo_fill");
        LOAD_SYM(G.h_cairo, p_cairo_stroke, "cairo_stroke");
        LOAD_SYM(G.h_cairo, p_cairo_set_line_width, "cairo_set_line_width");
        LOAD_SYM(G.h_cairo, p_cairo_paint, "cairo_paint");
        LOAD_SYM(G.h_cairo, p_cairo_move_to, "cairo_move_to");
        LOAD_SYM(G.h_cairo, p_cairo_save, "cairo_save");
        LOAD_SYM(G.h_cairo, p_cairo_restore, "cairo_restore");
        LOAD_SYM(G.h_cairo, p_cairo_clip, "cairo_clip");
        LOAD_SYM(G.h_cairo, p_cairo_scale, "cairo_scale");

        LOAD_SYM(G.h_pango, p_pango_font_description_from_string, "pango_font_description_from_string");
        LOAD_SYM(G.h_pango, p_pango_font_description_free, "pango_font_description_free");
        LOAD_SYM(G.h_pango, p_pango_context_get_metrics, "pango_context_get_metrics");
        LOAD_SYM(G.h_pango, p_pango_font_metrics_get_approximate_char_width, "pango_font_metrics_get_approximate_char_width");
        LOAD_SYM(G.h_pango, p_pango_font_metrics_get_ascent, "pango_font_metrics_get_ascent");
        LOAD_SYM(G.h_pango, p_pango_font_metrics_get_descent, "pango_font_metrics_get_descent");
        LOAD_SYM(G.h_pango, p_pango_font_metrics_unref, "pango_font_metrics_unref");
        LOAD_SYM(G.h_pangocairo, p_pango_cairo_create_layout, "pango_cairo_create_layout");
        LOAD_OPT(G.h_pangocairo, p_pango_cairo_update_layout, "pango_cairo_update_layout");
        LOAD_SYM(G.h_pango, p_pango_layout_set_font_description, "pango_layout_set_font_description");
        LOAD_SYM(G.h_pango, p_pango_layout_set_text, "pango_layout_set_text");
        LOAD_SYM(G.h_pango, p_pango_layout_set_attributes, "pango_layout_set_attributes");
        LOAD_OPT(G.h_pango, p_pango_layout_get_pixel_size, "pango_layout_get_pixel_size");
        LOAD_SYM(G.h_pangocairo, p_pango_cairo_show_layout, "pango_cairo_show_layout");
        LOAD_SYM(G.h_pango, p_pango_attr_list_new, "pango_attr_list_new");
        LOAD_SYM(G.h_pango, p_pango_attr_list_unref, "pango_attr_list_unref");
        LOAD_SYM(G.h_pango, p_pango_attr_list_insert, "pango_attr_list_insert");
        LOAD_SYM(G.h_pango, p_pango_attr_weight_new, "pango_attr_weight_new");
        LOAD_SYM(G.h_pango, p_pango_attr_style_new, "pango_attr_style_new");
        LOAD_SYM(G.h_pango, p_pango_attr_underline_new, "pango_attr_underline_new");
        LOAD_SYM(G.h_pango, p_pango_attr_strikethrough_new, "pango_attr_strikethrough_new");

        if (G.h_pixbuf) {
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_loader_new, "gdk_pixbuf_loader_new");
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_loader_write, "gdk_pixbuf_loader_write");
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_loader_close, "gdk_pixbuf_loader_close");
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_loader_get_pixbuf, "gdk_pixbuf_loader_get_pixbuf");
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_get_width, "gdk_pixbuf_get_width");
            LOAD_OPT(G.h_pixbuf, p_gdk_pixbuf_get_height, "gdk_pixbuf_get_height");
        }
        G.loaded = 1;
    }

    int argc = 1;
    char arg0[] = "bloodmacs";
    char *argv_arr[2] = { arg0, NULL };
    char **argv = argv_arr;
    if (!G.p_gtk_init_check(&argc, &argv)) {
        return -3;
    }

    // Detect live GDK display backend class (honors GDK_BACKEND=x11 even under Wayland)
    G.is_wayland = (wl && wl[0]) ? 1 : 0;
    GdkDisplay *disp = G.p_gdk_display_get_default ? G.p_gdk_display_get_default() : NULL;
    if (disp && G.p_g_type_name) {
        const GTypeInstance *inst = (const GTypeInstance *)disp;
        if (inst->g_class) {
            const gchar *tname = G.p_g_type_name(inst->g_class->g_type);
            if (tname) {
                G.is_wayland = (strstr(tname, "Wayland") != NULL) ? 1 : 0;
            }
        }
    }
    G.initialized = 1;
    g_last_pump_ms = monotonic_ms();
    return 0;
}

int32_t bm_abi_pgtk_display_info(int32_t *out_w, int32_t *out_h, int32_t *out_scale, int32_t *out_wayland) {
    if (!G.initialized) {
        if (out_w) *out_w = 1920;
        if (out_h) *out_h = 1080;
        if (out_scale) *out_scale = 1;
        if (out_wayland) *out_wayland = 0;
        return -1;
    }
    int w = 1920, h = 1080, sc = 1;
    GdkDisplay *disp = G.p_gdk_display_get_default();
    if (disp && G.p_gdk_monitor_get_geometry) {
        GdkMonitor *mon = G.p_gdk_display_get_primary_monitor ? G.p_gdk_display_get_primary_monitor(disp) : NULL;
        if (!mon && G.p_gdk_display_get_monitor) mon = G.p_gdk_display_get_monitor(disp, 0);
        if (mon) {
            GdkRectangle rect = { 0, 0, 1920, 1080 };
            G.p_gdk_monitor_get_geometry(mon, &rect);
            if (rect.width > 0) w = rect.width;
            if (rect.height > 0) h = rect.height;
            if (G.p_gdk_monitor_get_scale_factor) {
                int s = G.p_gdk_monitor_get_scale_factor(mon);
                if (s >= 1) sc = s;
            }
        }
    }
    if (out_w) *out_w = w;
    if (out_h) *out_h = h;
    if (out_scale) *out_scale = sc;
    if (out_wayland) *out_wayland = G.is_wayland;
    return 0;
}

int32_t bm_abi_pgtk_create_frame(
    int32_t parent_id,
    int32_t width_px,
    int32_t height_px,
    const uint8_t *title_ptr,
    uint64_t title_len,
    int32_t undecorated,
    int32_t no_accept_focus
) {
    if (!G.initialized && bm_abi_pgtk_init() != 0) return -1;
    int slot = -1;
    for (int i = 0; i < BM_PGTK_MAX_FRAMES; i++) {
        if (!g_frames[i].alive) { slot = i; break; }
    }
    if (slot < 0) return -2;

    BmPgtkFrame *f = &g_frames[slot];
    memset(f, 0, sizeof(*f));
    f->alive = 1;
    f->id = g_next_frame_id++;
    f->parent_id = parent_id;
    f->width_px = width_px >= 16 ? width_px : (parent_id > 0 ? 16 : 800);
    f->height_px = height_px >= 16 ? height_px : (parent_id > 0 ? 16 : 600);
    f->char_w = 9;
    f->char_h = 18;
    f->ascent = 14;
    f->scale = 1;
    f->visible = 1;

    GtkWindowType wtype = (parent_id > 0 && no_accept_focus) ? GTK_WINDOW_POPUP : GTK_WINDOW_TOPLEVEL;
    f->window = G.p_gtk_window_new(wtype);
    if (!f->window) {
        f->alive = 0;
        return -3;
    }

    char title_buf[256];
    size_t tl = (title_ptr && title_len > 0) ? (size_t)title_len : 0;
    if (tl > 255) tl = 255;
    if (tl > 0) {
        memcpy(title_buf, title_ptr, tl);
        title_buf[tl] = '\0';
    } else {
        strcpy(title_buf, "bloodmacs");
    }
    GtkWindow *gwin = (GtkWindow *)f->window;
    G.p_gtk_window_set_title(gwin, title_buf);
    G.p_gtk_window_set_default_size(gwin, f->width_px, f->height_px);
    if (undecorated || parent_id > 0) {
        G.p_gtk_window_set_decorated(gwin, FALSE);
    }
    if (no_accept_focus) {
        G.p_gtk_window_set_accept_focus(gwin, FALSE);
    }
    if (parent_id > 0) {
        BmPgtkFrame *pf = find_frame(parent_id);
        if (pf && pf->window) {
            G.p_gtk_window_set_transient_for(gwin, (GtkWindow *)pf->window);
        }
        if (G.p_gtk_window_set_skip_taskbar_hint) G.p_gtk_window_set_skip_taskbar_hint(gwin, TRUE);
        if (G.p_gtk_window_set_skip_pager_hint) G.p_gtk_window_set_skip_pager_hint(gwin, TRUE);
    }

    f->darea = G.p_gtk_drawing_area_new();
    G.p_gtk_widget_set_can_focus(f->darea, TRUE);
    G.p_gtk_widget_add_events(f->window, GDK_ALL_EVENTS_MASK);
    G.p_gtk_widget_add_events(f->darea, GDK_ALL_EVENTS_MASK);
    G.p_gtk_container_add((GtkContainer *)f->window, f->darea);

    f->font_desc = G.p_pango_font_description_from_string("Monospace 11");
    if (G.p_gtk_im_multicontext_new) {
        f->im_ctx = G.p_gtk_im_multicontext_new();
        if (f->im_ctx) {
            if (G.p_gtk_im_context_set_use_preedit) {
                G.p_gtk_im_context_set_use_preedit(f->im_ctx, FALSE);
            }
            G.p_g_signal_connect_data(f->im_ctx, "commit", (GCallback)on_im_commit_cb, f, NULL, 0);
        }
    }

    G.p_g_signal_connect_data(f->darea, "draw", (GCallback)on_draw_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "realize", (GCallback)on_realize_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "notify::scale-factor", (GCallback)on_scale_factor_notify_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "configure-event", (GCallback)on_configure_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "delete-event", (GCallback)on_delete_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "key-press-event", (GCallback)on_key_press_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "key-release-event", (GCallback)on_key_release_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->darea, "button-press-event", (GCallback)on_button_press_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->darea, "button-release-event", (GCallback)on_button_release_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->darea, "motion-notify-event", (GCallback)on_motion_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->darea, "scroll-event", (GCallback)on_scroll_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "focus-in-event", (GCallback)on_focus_in_cb, f, NULL, 0);
    G.p_g_signal_connect_data(f->window, "focus-out-event", (GCallback)on_focus_out_cb, f, NULL, 0);

    G.p_gtk_widget_show_all(f->window);
    if (!no_accept_focus) {
        G.p_gtk_widget_grab_focus(f->darea);
    }
    if (f->im_ctx && G.p_gtk_im_context_set_client_window) {
        GdkWindow *gw = G.p_gtk_widget_get_window(f->window);
        if (gw) G.p_gtk_im_context_set_client_window(f->im_ctx, gw);
    }

    // Pump initial Wayland/X11 realize events so widget dimensions, HiDPI scale, and Pango context are live
    (void)bm_abi_pgtk_pump_pending(16);
    refresh_font_metrics(f);
    f->scale = query_frame_scale(f);
    ensure_surface(f);
    return f->id;
}

int32_t bm_abi_pgtk_destroy_frame(int32_t win_id) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    f->alive = 0;
    if (f->cr) { G.p_cairo_destroy(f->cr); f->cr = NULL; }
    if (f->layout) { G.p_g_object_unref(f->layout); f->layout = NULL; }
    if (f->surface) { G.p_cairo_surface_destroy(f->surface); f->surface = NULL; }
    if (f->font_desc) { G.p_pango_font_description_free(f->font_desc); f->font_desc = NULL; }
    if (f->im_ctx) {
        if (G.p_gtk_im_context_set_client_window) {
            G.p_gtk_im_context_set_client_window(f->im_ctx, NULL);
        }
        G.p_g_object_unref(f->im_ctx);
        f->im_ctx = NULL;
    }
    if (f->window) { G.p_gtk_widget_destroy(f->window); f->window = NULL; f->darea = NULL; }
    (void)bm_abi_pgtk_pump_pending(8);
    return 0;
}

void bm_abi_pgtk_shutdown(void) {
    if (!G.initialized) return;
    for (int i = 0; i < BM_PGTK_MAX_FRAMES; i++) {
        if (g_frames[i].alive) {
            bm_abi_pgtk_destroy_frame(g_frames[i].id);
        }
    }
}

int32_t bm_abi_pgtk_set_title(int32_t win_id, const uint8_t *ptr, uint64_t len) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    char buf[256];
    size_t n = (ptr && len > 0) ? (size_t)len : 0;
    if (n > 255) n = 255;
    if (n > 0) memcpy(buf, ptr, n);
    buf[n] = '\0';
    G.p_gtk_window_set_title((GtkWindow *)f->window, buf);
    return 0;
}

int32_t bm_abi_pgtk_set_font(int32_t win_id, const uint8_t *ptr, uint64_t len) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !ptr || len == 0) return -1;
    char buf[256];
    size_t n = (size_t)len;
    if (n > 255) n = 255;
    memcpy(buf, ptr, n);
    buf[n] = '\0';
    PangoFontDescription *nd = G.p_pango_font_description_from_string(buf);
    if (!nd) return -2;
    if (f->font_desc) G.p_pango_font_description_free(f->font_desc);
    f->font_desc = nd;
    if (f->layout) G.p_pango_layout_set_font_description(f->layout, f->font_desc);
    f->surface_recreated = 1;
    refresh_font_metrics(f);
    return 0;
}

int32_t bm_abi_pgtk_resize_frame(int32_t win_id, int32_t width_px, int32_t height_px) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window || width_px <= 0 || height_px <= 0) return -1;
    f->width_px = width_px;
    f->height_px = height_px;
    G.p_gtk_window_resize((GtkWindow *)f->window, width_px, height_px);
    ensure_surface(f);
    return 0;
}

int32_t bm_abi_pgtk_move_frame(int32_t win_id, int32_t x, int32_t y) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    G.p_gtk_window_move((GtkWindow *)f->window, x, y);
    return 0;
}

int32_t bm_abi_pgtk_raise_frame(int32_t win_id) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    G.p_gtk_window_present((GtkWindow *)f->window);
    return 0;
}

int32_t bm_abi_pgtk_set_visible(int32_t win_id, int32_t visible) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    f->visible = visible ? 1 : 0;
    if (visible) G.p_gtk_widget_show_all(f->window);
    else G.p_gtk_widget_hide(f->window);
    return 0;
}

int32_t bm_abi_pgtk_get_geometry(
    int32_t win_id,
    int32_t *out_w_px,
    int32_t *out_h_px,
    int32_t *out_cw,
    int32_t *out_ch,
    int32_t *out_scale,
    int32_t *out_focused
) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    maybe_pump_wayland_ping();
    if (f->darea) {
        int aw = G.p_gtk_widget_get_allocated_width(f->darea);
        int ah = G.p_gtk_widget_get_allocated_height(f->darea);
        if (aw > 1 && ah > 1) {
            f->width_px = aw;
            f->height_px = ah;
        }
    }
    int32_t sc = query_frame_scale(f);
    if (sc >= 1 && sc != f->scale) {
        f->scale = sc;
        ensure_surface(f);
    }
    if (out_w_px) *out_w_px = f->width_px;
    if (out_h_px) *out_h_px = f->height_px;
    if (out_cw) *out_cw = f->char_w;
    if (out_ch) *out_ch = f->char_h;
    if (out_scale) *out_scale = f->scale;
    if (out_focused) *out_focused = f->focused;
    return 0;
}

// --- Real Cairo + PangoCairo + HarfBuzz Drawing API ---

static void set_rgb24(cairo_t *cr, uint32_t rgb) {
    double r = ((rgb >> 16) & 0xFFu) / 255.0;
    double g = ((rgb >> 8) & 0xFFu) / 255.0;
    double b = (rgb & 0xFFu) / 255.0;
    G.p_cairo_set_source_rgb(cr, r, g, b);
}

int32_t bm_abi_pgtk_begin_frame_partial(int32_t win_id, uint32_t bg_rgb, int32_t clear_full) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    maybe_pump_wayland_ping();
    int32_t sc = query_frame_scale(f);
    if (sc >= 1 && sc != f->scale) {
        f->scale = sc;
    }
    ensure_surface(f);
    if (!f->surface) return -2;
    // `clear_full < 0` is a no-op probe: skip Cairo draw only when surface was NOT recreated.
    if (clear_full < 0 && f->surface_recreated == 0) {
        return 2;
    }
    int need_full = (clear_full > 0) || (f->surface_recreated != 0);
    if (f->cr) G.p_cairo_destroy(f->cr);
    f->cr = G.p_cairo_create(f->surface);
    if (!f->cr) return -3;
    f->surface_recreated = 0;
    if (f->layout) {
        if (G.p_pango_cairo_update_layout) {
            G.p_pango_cairo_update_layout(f->cr, f->layout);
        } else {
            G.p_g_object_unref(f->layout);
            f->layout = NULL;
        }
    }
    if (need_full) {
        set_rgb24(f->cr, bg_rgb);
        G.p_cairo_paint(f->cr);
        return 1;
    }
    return 0;
}

int32_t bm_abi_pgtk_begin_frame(int32_t win_id, uint32_t bg_rgb) {
    return bm_abi_pgtk_begin_frame_partial(win_id, bg_rgb, 1) >= 0 ? 0 : -1;
}

int32_t bm_abi_pgtk_fill_rect(int32_t win_id, int32_t x, int32_t y, int32_t w, int32_t h, uint32_t rgb) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr) return -1;
    set_rgb24(f->cr, rgb);
    G.p_cairo_rectangle(f->cr, (double)x, (double)y, (double)w, (double)h);
    G.p_cairo_fill(f->cr);
    return 0;
}

int32_t bm_abi_pgtk_draw_text(
    int32_t win_id,
    int32_t x,
    int32_t y,
    const uint8_t *utf8_ptr,
    uint64_t utf8_len,
    uint32_t fg_rgb,
    uint32_t bg_rgb,
    uint32_t style_flags
) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr || !utf8_ptr || utf8_len == 0) return -1;
    uint32_t eff_fg = (style_flags & BM_STYLE_INVERSE) ? bg_rgb : fg_rgb;
    uint32_t eff_bg = (style_flags & BM_STYLE_INVERSE) ? fg_rgb : bg_rgb;

    if (!f->layout) {
        f->layout = G.p_pango_cairo_create_layout(f->cr);
        if (!f->layout) return -2;
        if (f->font_desc) G.p_pango_layout_set_font_description(f->layout, f->font_desc);
    }
    PangoLayout *layout = f->layout;
    int clamped_len = (utf8_len > (uint64_t)INT_MAX) ? INT_MAX : (int)utf8_len;
    G.p_pango_layout_set_text(layout, (const char *)utf8_ptr, clamped_len);

    // Always set or clear attributes before measuring/drawing so styles never bleed across spans
    if ((style_flags & (BM_STYLE_BOLD | BM_STYLE_ITALIC | BM_STYLE_UNDERLINE | BM_STYLE_STRIKE)) != 0) {
        PangoAttrList *attrs = G.p_pango_attr_list_new();
        if (attrs) {
            if (style_flags & BM_STYLE_BOLD)
                G.p_pango_attr_list_insert(attrs, G.p_pango_attr_weight_new(PANGO_WEIGHT_BOLD));
            if (style_flags & BM_STYLE_ITALIC)
                G.p_pango_attr_list_insert(attrs, G.p_pango_attr_style_new(PANGO_STYLE_ITALIC));
            if (style_flags & BM_STYLE_UNDERLINE)
                G.p_pango_attr_list_insert(attrs, G.p_pango_attr_underline_new(PANGO_UNDERLINE_SINGLE));
            if (style_flags & BM_STYLE_STRIKE)
                G.p_pango_attr_list_insert(attrs, G.p_pango_attr_strikethrough_new(TRUE));
            G.p_pango_layout_set_attributes(layout, attrs);
            G.p_pango_attr_list_unref(attrs);
        } else {
            G.p_pango_layout_set_attributes(layout, NULL);
        }
    } else {
        G.p_pango_layout_set_attributes(layout, NULL);
    }

    if ((style_flags & (BM_STYLE_HAS_BG | BM_STYLE_INVERSE)) != 0) {
        int bg_w = clamped_len * f->char_w;
        int bg_h = f->char_h;
        if (G.p_pango_layout_get_pixel_size) {
            int pw = 0, ph = 0;
            G.p_pango_layout_get_pixel_size(layout, &pw, &ph);
            if (pw > 0) bg_w = pw;
            if (ph > bg_h) bg_h = ph;
        }
        set_rgb24(f->cr, eff_bg);
        G.p_cairo_rectangle(f->cr, (double)x, (double)y, (double)bg_w, (double)bg_h);
        G.p_cairo_fill(f->cr);
    }

    set_rgb24(f->cr, eff_fg);
    G.p_cairo_move_to(f->cr, (double)x, (double)y);
    G.p_pango_cairo_show_layout(f->cr, layout);
    return 0;
}

int32_t bm_abi_pgtk_set_im_cursor_location(int32_t win_id, int32_t x, int32_t y, int32_t w, int32_t h) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->im_ctx || !G.p_gtk_im_context_set_cursor_location) return -1;
    int32_t cw = w > 0 ? w : 1;
    int32_t ch = h > 0 ? h : 1;
    if (f->im_cursor_valid
        && f->im_cursor_x == x && f->im_cursor_y == y
        && f->im_cursor_w == cw && f->im_cursor_h == ch) {
        return 0;
    }
    GdkRectangle area;
    area.x = x;
    area.y = y;
    area.width = cw;
    area.height = ch;
    G.p_gtk_im_context_set_cursor_location(f->im_ctx, &area);
    f->im_cursor_x = x;
    f->im_cursor_y = y;
    f->im_cursor_w = cw;
    f->im_cursor_h = ch;
    f->im_cursor_valid = 1;
    return 0;
}

int32_t bm_abi_pgtk_draw_cursor(int32_t win_id, int32_t x, int32_t y, int32_t w, int32_t h, uint32_t rgb, int32_t style) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr) return -1;
    if (f->focused && f->im_ctx && G.p_gtk_im_context_set_cursor_location) {
        (void)bm_abi_pgtk_set_im_cursor_location(win_id, x, y, w, h);
    }
    set_rgb24(f->cr, rgb);
    if (style == 1) {
        // Bar cursor (vertical line)
        G.p_cairo_rectangle(f->cr, (double)x, (double)y, 2.0, (double)h);
        G.p_cairo_fill(f->cr);
    } else if (style == 2) {
        // Hbar cursor (underline)
        G.p_cairo_rectangle(f->cr, (double)x, (double)(y + h - 2), (double)w, 2.0);
        G.p_cairo_fill(f->cr);
    } else if (style == 3) {
        // Hollow box (unfocused frame)
        G.p_cairo_set_line_width(f->cr, 1.0);
        G.p_cairo_rectangle(f->cr, (double)x + 0.5, (double)y + 0.5, (double)w - 1.0, (double)h - 1.0);
        G.p_cairo_stroke(f->cr);
    } else {
        // Solid box (semi-transparent so glyph remains legible)
        double r = ((rgb >> 16) & 0xFFu) / 255.0;
        double g = ((rgb >> 8) & 0xFFu) / 255.0;
        double b = (rgb & 0xFFu) / 255.0;
        G.p_cairo_set_source_rgba(f->cr, r, g, b, 0.72);
        G.p_cairo_rectangle(f->cr, (double)x, (double)y, (double)w, (double)h);
        G.p_cairo_fill(f->cr);
    }
    return 0;
}

// Renders a 1-bit fringe bitmap mask (continuation/truncation/breakpoint/overlay arrow)
// using Cairo's native `CAIRO_FORMAT_A1` surface (`cairo_image_surface_create_for_data` +
// `cairo_mask_surface`). Input `bits_ptr` is row-major MSB-first (`(width + 7) / 8` bytes per row).
int32_t bm_abi_pgtk_draw_fringe_bitmap(
    int32_t win_id,
    int32_t x,
    int32_t y,
    int32_t width,
    int32_t height,
    const uint8_t *bits_ptr,
    uint64_t bits_len,
    uint32_t fg_rgb
) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr || !bits_ptr || bits_len == 0) return -1;
    if (width < 1 || width > 64 || height < 1 || height > 128) return -2;
    if (!G.p_cairo_format_stride_for_width || !G.p_cairo_image_surface_create_for_data || !G.p_cairo_mask_surface) {
        return -3;
    }

    int stride = G.p_cairo_format_stride_for_width(CAIRO_FORMAT_A1, width);
    if (stride <= 0) return -4;

    size_t total_bytes = (size_t)stride * (size_t)height;
    uint8_t stack_buf[1024];
    uint8_t *a1_buf = stack_buf;
    int heap_alloc = 0;
    if (total_bytes > sizeof(stack_buf)) {
        a1_buf = (uint8_t *)calloc(1, total_bytes);
        if (!a1_buf) return -5;
        heap_alloc = 1;
    } else {
        memset(a1_buf, 0, total_bytes);
    }

    size_t row_bytes = (size_t)((width + 7) / 8);
    for (int row = 0; row < height; row++) {
        size_t src_row_off = (size_t)row * row_bytes;
        if (src_row_off >= (size_t)bits_len) break;
        uint8_t *dst_row = a1_buf + (size_t)row * (size_t)stride;
        for (int col = 0; col < width; col++) {
            size_t sbi = src_row_off + (size_t)(col >> 3);
            if (sbi >= (size_t)bits_len) break;
            uint8_t bit = (uint8_t)((bits_ptr[sbi] >> (7 - (col & 7))) & 1u);
            if (bit) {
#if defined(__BYTE_ORDER__) && (__BYTE_ORDER__ == __ORDER_BIG_ENDIAN__)
                dst_row[col >> 3] |= (uint8_t)(1u << (7 - (col & 7)));
#else
                dst_row[col >> 3] |= (uint8_t)(1u << (col & 7));
#endif
            }
        }
    }

    cairo_surface_t *mask = G.p_cairo_image_surface_create_for_data(
        a1_buf, CAIRO_FORMAT_A1, width, height, stride
    );
    if (!mask) {
        if (heap_alloc) free(a1_buf);
        return -6;
    }
    if (G.p_cairo_surface_mark_dirty) {
        G.p_cairo_surface_mark_dirty(mask);
    }

    G.p_cairo_save(f->cr);
    set_rgb24(f->cr, fg_rgb);
    G.p_cairo_mask_surface(f->cr, mask, (double)x, (double)y);
    G.p_cairo_restore(f->cr);

    G.p_cairo_surface_destroy(mask);
    if (heap_alloc) free(a1_buf);
    return 0;
}

int32_t bm_abi_pgtk_draw_image_bytes(
    int32_t win_id,
    int32_t x,
    int32_t y,
    int32_t max_w,
    int32_t max_h,
    const uint8_t *data_ptr,
    uint64_t data_len,
    int32_t *out_w,
    int32_t *out_h
) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr || !data_ptr || data_len == 0) return -1;
    if (!G.p_gdk_pixbuf_loader_new || !G.p_gdk_cairo_set_source_pixbuf) return -2;
    GdkPixbufLoader *loader = G.p_gdk_pixbuf_loader_new();
    if (!loader) return -3;
    // Pass NULL for GError** so corrupt image data never allocates or leaks a GLib GError
    gboolean ok = G.p_gdk_pixbuf_loader_write(loader, data_ptr, (gsize)data_len, NULL);
    if (ok) ok = G.p_gdk_pixbuf_loader_close(loader, NULL);
    else (void)G.p_gdk_pixbuf_loader_close(loader, NULL);
    if (!ok) {
        G.p_g_object_unref(loader);
        return -4;
    }
    GdkPixbuf *pb = G.p_gdk_pixbuf_loader_get_pixbuf(loader);
    if (!pb) {
        G.p_g_object_unref(loader);
        return -5;
    }
    int pw = G.p_gdk_pixbuf_get_width(pb);
    int ph = G.p_gdk_pixbuf_get_height(pb);
    if (out_w) *out_w = pw;
    if (out_h) *out_h = ph;
    double sx = 1.0, sy = 1.0;
    if (max_w > 0 && pw > max_w) sx = (double)max_w / (double)pw;
    if (max_h > 0 && ph > max_h) sy = (double)max_h / (double)ph;
    double s = sx < sy ? sx : sy;
    G.p_cairo_save(f->cr);
    G.p_cairo_scale(f->cr, s, s);
    G.p_gdk_cairo_set_source_pixbuf(f->cr, pb, (double)x / s, (double)y / s);
    G.p_cairo_paint(f->cr);
    G.p_cairo_restore(f->cr);
    G.p_g_object_unref(loader);
    return 0;
}

int32_t bm_abi_pgtk_end_frame_damage(int32_t win_id, int32_t dx, int32_t dy, int32_t dw, int32_t dh) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    if (f->cr) {
        G.p_cairo_destroy(f->cr);
        f->cr = NULL;
    }
    if (f->darea) {
        if (dw > 0 && dh > 0 && G.p_gtk_widget_queue_draw_area) {
            int64_t x0 = dx < 0 ? 0 : (int64_t)dx;
            int64_t y0 = dy < 0 ? 0 : (int64_t)dy;
            int64_t x1 = (int64_t)dx + (int64_t)dw;
            int64_t y1 = (int64_t)dy + (int64_t)dh;
            if (x1 > f->width_px) x1 = f->width_px;
            if (y1 > f->height_px) y1 = f->height_px;
            if (x1 > x0 && y1 > y0) {
                G.p_gtk_widget_queue_draw_area(f->darea, (gint)x0, (gint)y0, (gint)(x1 - x0), (gint)(y1 - y0));
            }
        } else {
            G.p_gtk_widget_queue_draw(f->darea);
        }
    }
    (void)bm_abi_pgtk_pump_pending(16);
    flush_display();
    return 0;
}

int32_t bm_abi_pgtk_end_frame(int32_t win_id) {
    return bm_abi_pgtk_end_frame_damage(win_id, 0, 0, 0, 0);
}

int32_t bm_abi_pgtk_maybe_pump(void) {
    if (!G.initialized || g_in_pump) return 0;
    int64_t now = monotonic_ms();
    if (now - g_last_pump_ms >= BM_PGTK_PING_THROTTLE_MS) {
        (void)bm_abi_pgtk_pump_pending(16);
    }
    // Check if user pressed C-g while a long Elisp/C operation was running so GUI quit works promptly
    uint32_t idx = g_ev_head;
    while (idx != g_ev_tail) {
        BmPgtkEvent *ev = &g_ev_queue[idx];
        uint32_t mod_mask = (uint32_t)(GDK_CONTROL_MASK | GDK_MOD1_MASK | GDK_SUPER_MASK | GDK_HYPER_MASK | GDK_META_MASK);
        if (ev->kind == BM_PGTK_EV_KEY
            && (((uint32_t)ev->b) & mod_mask) == (uint32_t)GDK_CONTROL_MASK
            && (ev->a == GDK_KEY_g || ev->a == GDK_KEY_G)) {
            // Remove this C-g event from queue by shifting remaining items down
            uint32_t cur = idx;
            while (cur != g_ev_tail) {
                uint32_t next = (cur + 1u) % BM_PGTK_EV_QUEUE_CAP;
                if (next == g_ev_tail) {
                    g_ev_tail = cur;
                    break;
                }
                g_ev_queue[cur] = g_ev_queue[next];
                cur = next;
            }
            return 1;
        }
        idx = (idx + 1u) % BM_PGTK_EV_QUEUE_CAP;
    }
    return 0;
}

// --- Responsive Wayland/GLib Event Pumping, `g_main_context_query` Poll Integration & Clipboard ---

// Non-blocking bounded GLib/Wayland event pump (answers Wayland `xdg_wm_base.ping` promptly
// without starving Emacs commands under heavy workloads).
int32_t bm_abi_pgtk_pump_pending(int32_t max_iters) {
    if (!G.initialized || g_in_pump) return 0;
    int32_t limit = max_iters > 0 ? max_iters : 32;
    if (limit > 256) limit = 256;

    GMainContext *ctx = G.p_g_main_context_default ? G.p_g_main_context_default() : NULL;
    g_in_pump = 1;
    int32_t count = 0;
    while (count < limit && G.p_g_main_context_pending(ctx)) {
        G.p_g_main_context_iteration(ctx, FALSE);
        count++;
    }
    g_last_pump_ms = monotonic_ms();
    g_in_pump = 0;
    if (count > 0) {
        flush_display();
    }
    return count;
}

// Runs one zero-busy-wait kernel `poll()` step over GLib's `GMainContext` up to `wait_ms`.
static int glib_poll_wait_once(int32_t wait_ms) {
    if (!G.p_g_main_context_acquire || !G.p_g_main_context_release
        || !G.p_g_main_context_prepare || !G.p_g_main_context_query
        || !G.p_g_main_context_check || !G.p_g_main_context_dispatch) {
        return 0;
    }
    GMainContext *ctx = G.p_g_main_context_default ? G.p_g_main_context_default() : NULL;
    if (!G.p_g_main_context_acquire(ctx)) {
        return 0;
    }

    gint max_prio = 0;
    gboolean ready = G.p_g_main_context_prepare(ctx, &max_prio);

    GPollFD stack_gfds[64];
    memset(stack_gfds, 0, sizeof(stack_gfds));
    GPollFD *gfds = stack_gfds;
    gint gcap = 64;
    gint glib_timeout = -1;
    gint nfds = G.p_g_main_context_query(ctx, max_prio, &glib_timeout, gfds, gcap);
    if (nfds > gcap) {
        gfds = (GPollFD *)calloc((size_t)nfds, sizeof(GPollFD));
        if (gfds) {
            gcap = nfds;
            nfds = G.p_g_main_context_query(ctx, max_prio, &glib_timeout, gfds, gcap);
            if (nfds > gcap) nfds = gcap;
        } else {
            gfds = stack_gfds;
            nfds = gcap;
        }
    }
    if (nfds < 0) nfds = 0;
    for (gint i = 0; i < nfds; i++) {
        gfds[i].revents = 0;
    }

    int32_t eff_wait = ready ? 0 : wait_ms;
    if (glib_timeout >= 0 && glib_timeout < eff_wait) {
        eff_wait = (int32_t)glib_timeout;
    }

    if (!ready && nfds > 0) {
        struct pollfd stack_pfds[64];
        struct pollfd *pfds = stack_pfds;
        gint p_nfds = nfds;
        if (p_nfds > 64) {
            pfds = (struct pollfd *)malloc((size_t)p_nfds * sizeof(struct pollfd));
            if (!pfds) {
                pfds = stack_pfds;
                p_nfds = 64;
            }
        }
        for (gint i = 0; i < p_nfds; i++) {
            pfds[i].fd = gfds[i].fd;
            pfds[i].events = glib_events_to_poll(gfds[i].events);
            pfds[i].revents = 0;
        }
        int prc = poll(pfds, (nfds_t)p_nfds, eff_wait);
        if (prc > 0) {
            for (gint i = 0; i < p_nfds; i++) {
                gfds[i].revents = poll_revents_to_glib(pfds[i].revents);
            }
        }
        if (pfds != stack_pfds) free(pfds);
    } else if (!ready && eff_wait > 0) {
        struct timespec sl;
        sl.tv_sec = eff_wait / 1000;
        sl.tv_nsec = (long)(eff_wait % 1000) * 1000000L;
        nanosleep(&sl, NULL);
    }

    if (G.p_g_main_context_check(ctx, max_prio, gfds, nfds)) {
        g_in_pump = 1;
        G.p_g_main_context_dispatch(ctx);
        g_in_pump = 0;
        flush_display();
    }
    G.p_g_main_context_release(ctx);
    g_last_pump_ms = monotonic_ms();
    if (gfds != stack_gfds) free(gfds);
    return 1;
}

int32_t bm_abi_pgtk_poll_event(
    int32_t timeout_ms,
    int32_t *out_kind,
    int32_t *out_win_id,
    int64_t *out_a,
    int64_t *out_b,
    int64_t *out_c,
    int64_t *out_d,
    uint8_t *out_text,
    uint64_t out_text_cap,
    uint64_t *out_text_len
) {
    if (out_kind) *out_kind = BM_PGTK_EV_NONE;
    if (out_win_id) *out_win_id = 0;
    if (out_a) *out_a = 0;
    if (out_b) *out_b = 0;
    if (out_c) *out_c = 0;
    if (out_d) *out_d = 0;
    if (out_text_len) *out_text_len = 0;
    if (!G.initialized) return -1;

    int64_t deadline = timeout_ms > 0 ? (monotonic_ms() + (int64_t)timeout_ms) : 0;
    while (g_ev_head == g_ev_tail) {
        // Bounded non-blocking drain first so Wayland pings and queued input dispatch promptly
        (void)bm_abi_pgtk_pump_pending(32);
        if (g_ev_head != g_ev_tail) break;
        if (timeout_ms <= 0) {
            return 0;
        }
        int64_t now = monotonic_ms();
        if (now >= deadline) {
            return 0;
        }
        int64_t rem = deadline - now;
        int32_t wait_ms = rem > 5000 ? 5000 : (int32_t)rem;
        if (!glib_poll_wait_once(wait_ms)) {
            struct timespec sl;
            int32_t slice = wait_ms > 8 ? 8 : wait_ms;
            sl.tv_sec = 0;
            sl.tv_nsec = (long)slice * 1000000L;
            nanosleep(&sl, NULL);
        }
    }

    BmPgtkEvent ev = g_ev_queue[g_ev_head];
    g_ev_head = (g_ev_head + 1u) % BM_PGTK_EV_QUEUE_CAP;
    if (out_kind) *out_kind = ev.kind;
    if (out_win_id) *out_win_id = ev.win_id;
    if (out_a) *out_a = ev.a;
    if (out_b) *out_b = ev.b;
    if (out_c) *out_c = ev.c;
    if (out_d) *out_d = ev.d;
    if (out_text && out_text_cap > 0 && ev.text_len > 0) {
        uint64_t n = ev.text_len;
        if (n > out_text_cap) n = out_text_cap;
        memcpy(out_text, ev.text, (size_t)n);
        if (out_text_len) *out_text_len = n;
    }
    return 1;
}

int32_t bm_abi_pgtk_unget_event(
    int32_t kind,
    int32_t win_id,
    int64_t a,
    int64_t b,
    int64_t c,
    int64_t d,
    const uint8_t *text_ptr,
    uint64_t text_len
) {
    if (!G.initialized || kind == BM_PGTK_EV_NONE) return 0;
    uint32_t prev = (g_ev_head + BM_PGTK_EV_QUEUE_CAP - 1u) % BM_PGTK_EV_QUEUE_CAP;
    if (prev == g_ev_tail) {
        // Queue full: drop oldest tail to preserve head event ordering
        g_ev_tail = (g_ev_tail + BM_PGTK_EV_QUEUE_CAP - 1u) % BM_PGTK_EV_QUEUE_CAP;
    }
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = kind;
    ev.win_id = win_id;
    ev.a = a;
    ev.b = b;
    ev.c = c;
    ev.d = d;
    if (text_ptr && text_len > 0) {
        uint64_t n = text_len > 64u ? 64u : text_len;
        memcpy(ev.text, text_ptr, (size_t)n);
        ev.text_len = (uint32_t)n;
    }
    g_ev_head = prev;
    g_ev_queue[g_ev_head] = ev;
    return 1;
}

int32_t bm_abi_pgtk_set_clipboard(int32_t sel_kind, const uint8_t *ptr, uint64_t len) {
    if (!G.initialized || !G.p_gtk_clipboard_get || !G.p_gtk_clipboard_set_text || !G.p_gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.p_gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.p_gtk_clipboard_get(atom);
    if (!cb) return -2;
    gint clamped_len = (len > (uint64_t)INT_MAX) ? INT_MAX : (gint)len;
    G.p_gtk_clipboard_set_text(cb, ptr ? (const gchar *)ptr : "", clamped_len);
    return 0;
}

int32_t bm_abi_pgtk_get_clipboard(int32_t sel_kind, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!G.initialized || !G.p_gtk_clipboard_get || !G.p_gtk_clipboard_wait_for_text || !G.p_gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.p_gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.p_gtk_clipboard_get(atom);
    if (!cb) return -2;
    gchar *txt = G.p_gtk_clipboard_wait_for_text(cb);
    if (!txt) return 0;
    size_t n = strlen(txt);
    if (n > (size_t)out_cap) n = (size_t)out_cap;
    if (out_buf && n > 0) memcpy(out_buf, txt, n);
    if (out_len) *out_len = (uint64_t)n;
    G.p_g_free(txt);
    return 1;
}

int32_t bm_abi_pgtk_clear_clipboard(int32_t sel_kind) {
    if (!G.initialized || !G.p_gtk_clipboard_get || !G.p_gtk_clipboard_clear || !G.p_gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.p_gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.p_gtk_clipboard_get(atom);
    if (!cb) return -2;
    G.p_gtk_clipboard_clear(cb);
    return 0;
}

int32_t bm_abi_pgtk_set_im_enabled(int32_t enabled) {
    g_im_enabled = enabled ? 1 : 0;
    if (!g_im_enabled && G.initialized && G.p_gtk_im_context_reset) {
        for (int i = 0; i < BM_PGTK_MAX_FRAMES; i++) {
            if (g_frames[i].alive && g_frames[i].im_ctx) {
                G.p_gtk_im_context_reset(g_frames[i].im_ctx);
            }
        }
    }
    return 0;
}

// =========================================================================
// Real Linux Fontconfig System Font Enumeration (`font-family-list`)
// Uses official <fontconfig/fontconfig.h> types with lazy dlopen("libfontconfig.so.1")
// so --batch and -nw pay zero startup time and zero direct DT_NEEDED dependencies.
// =========================================================================

static char *g_fc_families_buf = NULL;
static size_t g_fc_families_len = 0;
static int g_fc_families_loaded = 0;

static int cmp_cstr_ptr(const void *a, const void *b) {
    const char *sa = *(const char *const *)a;
    const char *sb = *(const char *const *)b;
    return strcmp(sa, sb);
}

int32_t bm_abi_pgtk_list_font_families(uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!g_fc_families_loaded) {
        g_fc_families_loaded = 1;
        void *h_fc = dlopen("libfontconfig.so.1", RTLD_LAZY | RTLD_LOCAL);
        if (h_fc) {
            FcConfig *(*p_FcInitLoadConfigAndFonts)(void) = NULL;
            void (*p_FcConfigDestroy)(FcConfig *) = NULL;
            FcPattern *(*p_FcPatternCreate)(void) = NULL;
            void (*p_FcPatternDestroy)(FcPattern *) = NULL;
            FcObjectSet *(*p_FcObjectSetCreate)(void) = NULL;
            FcBool (*p_FcObjectSetAdd)(FcObjectSet *, const char *) = NULL;
            void (*p_FcObjectSetDestroy)(FcObjectSet *) = NULL;
            FcFontSet *(*p_FcFontList)(FcConfig *, FcPattern *, FcObjectSet *) = NULL;
            void (*p_FcFontSetDestroy)(FcFontSet *) = NULL;
            FcResult (*p_FcPatternGetString)(const FcPattern *, const char *, int, FcChar8 **) = NULL;

            *(void **)(&p_FcInitLoadConfigAndFonts) = dlsym(h_fc, "FcInitLoadConfigAndFonts");
            *(void **)(&p_FcConfigDestroy) = dlsym(h_fc, "FcConfigDestroy");
            *(void **)(&p_FcPatternCreate) = dlsym(h_fc, "FcPatternCreate");
            *(void **)(&p_FcPatternDestroy) = dlsym(h_fc, "FcPatternDestroy");
            *(void **)(&p_FcObjectSetCreate) = dlsym(h_fc, "FcObjectSetCreate");
            *(void **)(&p_FcObjectSetAdd) = dlsym(h_fc, "FcObjectSetAdd");
            *(void **)(&p_FcObjectSetDestroy) = dlsym(h_fc, "FcObjectSetDestroy");
            *(void **)(&p_FcFontList) = dlsym(h_fc, "FcFontList");
            *(void **)(&p_FcFontSetDestroy) = dlsym(h_fc, "FcFontSetDestroy");
            *(void **)(&p_FcPatternGetString) = dlsym(h_fc, "FcPatternGetString");

            if (p_FcInitLoadConfigAndFonts && p_FcPatternCreate && p_FcPatternDestroy
                && p_FcObjectSetCreate && p_FcObjectSetAdd && p_FcObjectSetDestroy
                && p_FcFontList && p_FcFontSetDestroy && p_FcPatternGetString) {
                FcConfig *cfg = p_FcInitLoadConfigAndFonts();
                FcPattern *pat = p_FcPatternCreate();
                FcObjectSet *os = p_FcObjectSetCreate();
                if (pat && os) {
                    p_FcObjectSetAdd(os, FC_FAMILY);
                    FcFontSet *fs = p_FcFontList(cfg, pat, os);
                    if (fs && fs->nfont > 0 && fs->fonts) {
                        const char **names = (const char **)malloc((size_t)fs->nfont * sizeof(const char *));
                        size_t n_names = 0;
                        if (names) {
                            for (int i = 0; i < fs->nfont; i++) {
                                FcChar8 *fam = NULL;
                                if (p_FcPatternGetString(fs->fonts[i], FC_FAMILY, 0, &fam) == FcResultMatch
                                    && fam && fam[0] != '\0') {
                                    names[n_names++] = (const char *)fam;
                                }
                            }
                            if (n_names > 1) {
                                qsort(names, n_names, sizeof(const char *), cmp_cstr_ptr);
                            }
                            size_t total = 0;
                            for (size_t i = 0; i < n_names; i++) {
                                if (i > 0 && strcmp(names[i], names[i - 1]) == 0) continue;
                                total += strlen(names[i]) + 1;
                            }
                            if (total > 0) {
                                g_fc_families_buf = (char *)malloc(total + 1);
                                if (g_fc_families_buf) {
                                    size_t pos = 0;
                                    for (size_t i = 0; i < n_names; i++) {
                                        if (i > 0 && strcmp(names[i], names[i - 1]) == 0) continue;
                                        size_t sl = strlen(names[i]);
                                        memcpy(g_fc_families_buf + pos, names[i], sl);
                                        pos += sl;
                                        g_fc_families_buf[pos++] = '\n';
                                    }
                                    g_fc_families_buf[pos] = '\0';
                                    g_fc_families_len = pos;
                                }
                            }
                            free(names);
                        }
                    }
                    if (fs) p_FcFontSetDestroy(fs);
                }
                if (os) p_FcObjectSetDestroy(os);
                if (pat) p_FcPatternDestroy(pat);
                if (cfg && p_FcConfigDestroy) p_FcConfigDestroy(cfg);
            }
        }
    }
    if (!g_fc_families_buf || g_fc_families_len == 0) return 0;
    size_t copy_n = g_fc_families_len;
    if (copy_n > (size_t)out_cap) copy_n = (size_t)out_cap;
    if (out_buf && copy_n > 0) memcpy(out_buf, g_fc_families_buf, copy_n);
    if (out_len) *out_len = (uint64_t)copy_n;
    return 1;
}
