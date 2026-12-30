// Bloodmacs Native Linux PGTK Bridge (GTK3 + GDK3 + Cairo + Pango + PangoCairo + HarfBuzz + GdkPixbuf)
// Loaded lazily via dlopen() ONLY when launching a graphical frame so --batch and -nw pay
// zero startup time and zero extra RAM while GUI sessions run 100% native GTK3 on Wayland/X11.

#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
#include <time.h>

// Opaque GTK/GDK/Cairo/Pango/GObject types
typedef void GtkWidget;
typedef void GtkWindow;
typedef void GtkDrawingArea;
typedef void GtkIMContext;
typedef void GtkClipboard;
typedef void GdkDisplay;
typedef void GdkMonitor;
typedef void GdkWindow;
typedef void GdkPixbuf;
typedef void GdkPixbufLoader;
typedef void cairo_t;
typedef void cairo_surface_t;
typedef void PangoLayout;
typedef void PangoFontDescription;
typedef void PangoContext;
typedef void PangoFontMetrics;
typedef void PangoAttrList;
typedef void PangoAttribute;
typedef void GMainContext;
typedef void GError;
typedef void *GdkAtom;
typedef int gboolean;
typedef unsigned int guint;
typedef int gint;
typedef unsigned long gulong;
typedef void (*GCallback)(void);

typedef struct { int x, y, width, height; } BmGdkRect;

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

// GDK modifier masks (verified against system gtk+-3.0 headers on Linux x86-64)
#define BM_GDK_SHIFT_MASK   1u
#define BM_GDK_CONTROL_MASK 4u
#define BM_GDK_MOD1_MASK    8u
#define BM_GDK_SUPER_MASK   67108864u
#define BM_GDK_HYPER_MASK   134217728u
#define BM_GDK_META_MASK    268435456u

// GDK event mask for GtkDrawingArea / GtkWindow (GDK_ALL_EVENTS_MASK = 0x3FFFFFE)
#define BM_GDK_ALL_EVENTS_MASK 0x3FFFFFE

#define BM_CAIRO_FORMAT_ARGB32 0
#define BM_PANGO_SCALE         1024
#define BM_PANGO_WEIGHT_BOLD   700
#define BM_PANGO_STYLE_ITALIC  2
#define BM_PANGO_UNDERLINE_SINGLE 1

#define BM_PGTK_MAX_FRAMES 64
#define BM_PGTK_EV_QUEUE_CAP 256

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
    int32_t width_px;
    int32_t height_px;
    int32_t surf_w;
    int32_t surf_h;
    int32_t char_w;
    int32_t char_h;
    int32_t ascent;
    int32_t scale;
    int32_t focused;
    int32_t visible;
    int32_t close_requested;
} BmPgtkFrame;

// Dynamic function table loaded via dlopen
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
    gboolean (*gtk_init_check)(int *argc, char ***argv);
    GtkWidget *(*gtk_window_new)(int type);
    void (*gtk_window_set_title)(GtkWindow *w, const char *title);
    void (*gtk_window_set_default_size)(GtkWindow *w, gint w_px, gint h_px);
    void (*gtk_window_resize)(GtkWindow *w, gint w_px, gint h_px);
    void (*gtk_window_move)(GtkWindow *w, gint x, gint y);
    void (*gtk_window_present)(GtkWindow *w);
    void (*gtk_window_set_decorated)(GtkWindow *w, gboolean setting);
    void (*gtk_window_set_accept_focus)(GtkWindow *w, gboolean setting);
    void (*gtk_window_set_transient_for)(GtkWindow *w, GtkWindow *parent);
    void (*gtk_window_set_skip_taskbar_hint)(GtkWindow *w, gboolean setting);
    void (*gtk_window_set_skip_pager_hint)(GtkWindow *w, gboolean setting);
    GtkWidget *(*gtk_drawing_area_new)(void);
    void (*gtk_container_add)(GtkWidget *container, GtkWidget *widget);
    void (*gtk_widget_show_all)(GtkWidget *widget);
    void (*gtk_widget_hide)(GtkWidget *widget);
    void (*gtk_widget_destroy)(GtkWidget *widget);
    void (*gtk_widget_set_can_focus)(GtkWidget *widget, gboolean can_focus);
    void (*gtk_widget_grab_focus)(GtkWidget *widget);
    void (*gtk_widget_add_events)(GtkWidget *widget, gint events);
    void (*gtk_widget_queue_draw)(GtkWidget *widget);
    gint (*gtk_widget_get_allocated_width)(GtkWidget *widget);
    gint (*gtk_widget_get_allocated_height)(GtkWidget *widget);
    gint (*gtk_widget_get_scale_factor)(GtkWidget *widget);
    GdkWindow *(*gtk_widget_get_window)(GtkWidget *widget);
    PangoContext *(*gtk_widget_get_pango_context)(GtkWidget *widget);
    GtkIMContext *(*gtk_im_multicontext_new)(void);
    void (*gtk_im_context_set_client_window)(GtkIMContext *ctx, GdkWindow *win);
    void (*gtk_im_context_focus_in)(GtkIMContext *ctx);
    void (*gtk_im_context_focus_out)(GtkIMContext *ctx);
    gboolean (*gtk_im_context_filter_keypress)(GtkIMContext *ctx, void *ev);
    GtkClipboard *(*gtk_clipboard_get)(GdkAtom selection);
    void (*gtk_clipboard_set_text)(GtkClipboard *cb, const char *text, gint len);
    char *(*gtk_clipboard_wait_for_text)(GtkClipboard *cb);
    void (*gtk_clipboard_clear)(GtkClipboard *cb);

    // GDK3
    GdkDisplay *(*gdk_display_get_default)(void);
    const char *(*gdk_display_get_name)(GdkDisplay *d);
    GdkMonitor *(*gdk_display_get_primary_monitor)(GdkDisplay *d);
    GdkMonitor *(*gdk_display_get_monitor)(GdkDisplay *d, int num);
    void (*gdk_monitor_get_geometry)(GdkMonitor *m, BmGdkRect *rect);
    int (*gdk_monitor_get_scale_factor)(GdkMonitor *m);
    GdkAtom (*gdk_atom_intern_static_string)(const char *str);
    guint (*gdk_keyval_to_unicode)(guint keyval);
    void (*gdk_cairo_set_source_pixbuf)(cairo_t *cr, const GdkPixbuf *pixbuf, double x, double y);

    // GObject / GLib
    gulong (*g_signal_connect_data)(void *inst, const char *sig, GCallback cb, void *data, void *destroy, int flags);
    void (*g_object_unref)(void *obj);
    void (*g_free)(void *ptr);
    gboolean (*g_main_context_iteration)(GMainContext *ctx, gboolean may_block);
    gboolean (*g_main_context_pending)(GMainContext *ctx);

    // Cairo
    cairo_surface_t *(*cairo_image_surface_create)(int format, int w, int h);
    void (*cairo_surface_destroy)(cairo_surface_t *surf);
    cairo_t *(*cairo_create)(cairo_surface_t *surf);
    void (*cairo_destroy)(cairo_t *cr);
    void (*cairo_set_source_rgb)(cairo_t *cr, double r, double g, double b);
    void (*cairo_set_source_rgba)(cairo_t *cr, double r, double g, double b, double a);
    void (*cairo_set_source_surface)(cairo_t *cr, cairo_surface_t *surf, double x, double y);
    void (*cairo_rectangle)(cairo_t *cr, double x, double y, double w, double h);
    void (*cairo_fill)(cairo_t *cr);
    void (*cairo_stroke)(cairo_t *cr);
    void (*cairo_set_line_width)(cairo_t *cr, double w);
    void (*cairo_paint)(cairo_t *cr);
    void (*cairo_move_to)(cairo_t *cr, double x, double y);
    void (*cairo_save)(cairo_t *cr);
    void (*cairo_restore)(cairo_t *cr);
    void (*cairo_clip)(cairo_t *cr);
    void (*cairo_scale)(cairo_t *cr, double sx, double sy);

    // Pango & PangoCairo (HarfBuzz shaping is built into Pango >= 1.44)
    PangoFontDescription *(*pango_font_description_from_string)(const char *str);
    PangoFontDescription *(*pango_font_description_copy)(const PangoFontDescription *desc);
    void (*pango_font_description_set_family)(PangoFontDescription *desc, const char *family);
    int (*pango_font_description_get_size)(const PangoFontDescription *desc);
    void (*pango_font_description_set_size)(PangoFontDescription *desc, int size);
    void (*pango_font_description_free)(PangoFontDescription *desc);
    PangoFontMetrics *(*pango_context_get_metrics)(PangoContext *ctx, const PangoFontDescription *desc, void *lang);
    int (*pango_font_metrics_get_approximate_char_width)(PangoFontMetrics *m);
    int (*pango_font_metrics_get_ascent)(PangoFontMetrics *m);
    int (*pango_font_metrics_get_descent)(PangoFontMetrics *m);
    void (*pango_font_metrics_unref)(PangoFontMetrics *m);
    PangoLayout *(*pango_cairo_create_layout)(cairo_t *cr);
    void (*pango_layout_set_font_description)(PangoLayout *layout, const PangoFontDescription *desc);
    void (*pango_layout_set_text)(PangoLayout *layout, const char *text, int len);
    void (*pango_layout_set_attributes)(PangoLayout *layout, PangoAttrList *attrs);
    void (*pango_layout_get_pixel_size)(PangoLayout *layout, int *width, int *height);
    void (*pango_cairo_show_layout)(cairo_t *cr, PangoLayout *layout);
    PangoAttrList *(*pango_attr_list_new)(void);
    void (*pango_attr_list_unref)(PangoAttrList *list);
    void (*pango_attr_list_insert)(PangoAttrList *list, PangoAttribute *attr);
    PangoAttribute *(*pango_attr_weight_new)(int weight);
    PangoAttribute *(*pango_attr_style_new)(int style);
    PangoAttribute *(*pango_attr_underline_new)(int underline);
    PangoAttribute *(*pango_attr_strikethrough_new)(gboolean strike);

    // GdkPixbuf (PNG/JPEG/GIF/SVG/WebP inline image decoding)
    GdkPixbufLoader *(*gdk_pixbuf_loader_new)(void);
    gboolean (*gdk_pixbuf_loader_write)(GdkPixbufLoader *loader, const uint8_t *buf, size_t count, GError **err);
    gboolean (*gdk_pixbuf_loader_close)(GdkPixbufLoader *loader, GError **err);
    GdkPixbuf *(*gdk_pixbuf_loader_get_pixbuf)(GdkPixbufLoader *loader);
    int (*gdk_pixbuf_get_width)(const GdkPixbuf *pb);
    int (*gdk_pixbuf_get_height)(const GdkPixbuf *pb);
} BmGtkApi;

static BmGtkApi G;
static BmPgtkFrame g_frames[BM_PGTK_MAX_FRAMES];
static int32_t g_next_frame_id = 1;
static BmPgtkEvent g_ev_queue[BM_PGTK_EV_QUEUE_CAP];
static uint32_t g_ev_head = 0;
static uint32_t g_ev_tail = 0;
static int32_t g_im_enabled = 1;

static void push_event(const BmPgtkEvent *ev) {
    uint32_t next = (g_ev_tail + 1u) % BM_PGTK_EV_QUEUE_CAP;
    if (next == g_ev_head) {
        // Drop oldest motion event or advance head if queue full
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

static void refresh_font_metrics(BmPgtkFrame *f) {
    if (!f || !f->darea || !f->font_desc || !G.gtk_widget_get_pango_context) return;
    PangoContext *pctx = G.gtk_widget_get_pango_context(f->darea);
    if (!pctx) return;
    PangoFontMetrics *m = G.pango_context_get_metrics(pctx, f->font_desc, NULL);
    if (!m) return;
    int cw = G.pango_font_metrics_get_approximate_char_width(m) / BM_PANGO_SCALE;
    int asc = G.pango_font_metrics_get_ascent(m) / BM_PANGO_SCALE;
    int desc = G.pango_font_metrics_get_descent(m) / BM_PANGO_SCALE;
    G.pango_font_metrics_unref(m);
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
    if (f->surface && f->surf_w == w && f->surf_h == h) return;
    if (f->cr) {
        G.cairo_destroy(f->cr);
        f->cr = NULL;
    }
    if (f->surface) {
        G.cairo_surface_destroy(f->surface);
        f->surface = NULL;
    }
    f->surface = G.cairo_image_surface_create(BM_CAIRO_FORMAT_ARGB32, w, h);
    f->surf_w = w;
    f->surf_h = h;
    if (f->surface) {
        cairo_t *c = G.cairo_create(f->surface);
        if (c) {
            G.cairo_set_source_rgb(c, 0.11, 0.12, 0.15);
            G.cairo_paint(c);
            G.cairo_destroy(c);
        }
    }
}

// --- GTK3 Signal Callbacks ---

static gboolean on_draw_cb(GtkWidget *widget, cairo_t *cr, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return 0;
    if (f->surface) {
        G.cairo_set_source_surface(cr, f->surface, 0.0, 0.0);
        G.cairo_paint(cr);
    } else {
        G.cairo_set_source_rgb(cr, 0.11, 0.12, 0.15);
        G.cairo_paint(cr);
    }
    return 0;
}

static gboolean on_configure_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    int32_t w = 0, h = 0;
    memcpy(&w, p + 28, sizeof(int32_t));
    memcpy(&h, p + 32, sizeof(int32_t));
    if (w > 0 && h > 0 && (w != f->width_px || h != f->height_px)) {
        f->width_px = w;
        f->height_px = h;
        if (G.gtk_widget_get_scale_factor) {
            int sc = G.gtk_widget_get_scale_factor(f->window);
            if (sc >= 1) f->scale = sc;
        }
        ensure_surface(f);
        BmPgtkEvent ev;
        memset(&ev, 0, sizeof(ev));
        ev.kind = BM_PGTK_EV_RESIZE;
        ev.win_id = f->id;
        ev.a = w;
        ev.b = h;
        ev.c = f->char_w > 0 ? (w / f->char_w) : 80;
        ev.d = f->char_h > 0 ? (h / f->char_h) : 24;
        push_event(&ev);
    }
    return 0;
}

static gboolean on_delete_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    (void)ev_raw;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return 0;
    f->close_requested = 1;
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_CLOSE;
    ev.win_id = f->id;
    push_event(&ev);
    // Return TRUE so Bloodmacs controls frame destruction cleanly
    return 1;
}

static void on_im_commit_cb(GtkIMContext *ctx, const char *str, void *user_data) {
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
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_TEXT;
    ev.win_id = f->id;
    ev.text_len = (uint32_t)len;
    memcpy(ev.text, str, len);
    push_event(&ev);
}

static gboolean on_key_press_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    uint32_t state = 0;
    uint32_t keyval = 0;
    uint16_t hwcode = 0;
    memcpy(&state, p + 24, sizeof(uint32_t));
    memcpy(&keyval, p + 28, sizeof(uint32_t));
    memcpy(&hwcode, p + 48, sizeof(uint16_t));

    // Ignore pure modifier keysyms (Shift/Control/Alt/Super/Hyper/Meta/CapsLock)
    if (keyval >= 0xFFE1u && keyval <= 0xFFEEu) {
        return 0;
    }

    // Let GtkIMContext filter all non-Control/Meta/Super keys (handles dead keys & active IME preedit,
    // including Backspace/Return/Escape during composition) when `pgtk-use-im-context` is enabled.
    int has_cmd_mod = (state & (BM_GDK_CONTROL_MASK | BM_GDK_MOD1_MASK | BM_GDK_SUPER_MASK | BM_GDK_HYPER_MASK | BM_GDK_META_MASK)) != 0;
    if (g_im_enabled && !has_cmd_mod && f->im_ctx && G.gtk_im_context_filter_keypress) {
        if (G.gtk_im_context_filter_keypress(f->im_ctx, ev_raw)) {
            return 1;
        }
    }

    uint32_t uni = G.gdk_keyval_to_unicode ? G.gdk_keyval_to_unicode(keyval) : 0u;
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_KEY;
    ev.win_id = f->id;
    ev.a = (int64_t)keyval;
    ev.b = (int64_t)state;
    ev.c = (int64_t)uni;
    ev.d = (int64_t)hwcode;
    push_event(&ev);
    return 1;
}

static gboolean on_button_press_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    double x = 0.0, y = 0.0;
    uint32_t state = 0, button = 0;
    memcpy(&x, p + 24, sizeof(double));
    memcpy(&y, p + 32, sizeof(double));
    memcpy(&state, p + 48, sizeof(uint32_t));
    memcpy(&button, p + 52, sizeof(uint32_t));
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_BUTTON_PRESS;
    ev.win_id = f->id;
    ev.a = (int64_t)button;
    ev.b = (int64_t)state;
    ev.c = (int64_t)x;
    ev.d = (int64_t)y;
    push_event(&ev);
    return 1;
}

static gboolean on_button_release_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    double x = 0.0, y = 0.0;
    uint32_t state = 0, button = 0;
    memcpy(&x, p + 24, sizeof(double));
    memcpy(&y, p + 32, sizeof(double));
    memcpy(&state, p + 48, sizeof(uint32_t));
    memcpy(&button, p + 52, sizeof(uint32_t));
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_BUTTON_RELEASE;
    ev.win_id = f->id;
    ev.a = (int64_t)button;
    ev.b = (int64_t)state;
    ev.c = (int64_t)x;
    ev.d = (int64_t)y;
    push_event(&ev);
    return 1;
}

static gboolean on_motion_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    double x = 0.0, y = 0.0;
    uint32_t state = 0;
    memcpy(&x, p + 24, sizeof(double));
    memcpy(&y, p + 32, sizeof(double));
    memcpy(&state, p + 48, sizeof(uint32_t));
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_MOTION;
    ev.win_id = f->id;
    ev.a = (int64_t)state;
    ev.b = 0;
    ev.c = (int64_t)x;
    ev.d = (int64_t)y;
    push_event(&ev);
    return 0;
}

static gboolean on_scroll_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive || !ev_raw) return 0;
    const uint8_t *p = (const uint8_t *)ev_raw;
    double x = 0.0, y = 0.0, dx = 0.0, dy = 0.0;
    uint32_t state = 0, dir = 0;
    memcpy(&x, p + 24, sizeof(double));
    memcpy(&y, p + 32, sizeof(double));
    memcpy(&state, p + 40, sizeof(uint32_t));
    memcpy(&dir, p + 44, sizeof(uint32_t));
    memcpy(&dx, p + 72, sizeof(double));
    memcpy(&dy, p + 80, sizeof(double));
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_SCROLL;
    ev.win_id = f->id;
    ev.a = (int64_t)dir;
    ev.b = (int64_t)state;
    ev.c = (int64_t)(dx * 100.0);
    ev.d = (int64_t)(dy * 100.0);
    push_event(&ev);
    return 1;
}

static gboolean on_focus_in_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget; (void)ev_raw;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return 0;
    f->focused = 1;
    if (f->im_ctx && G.gtk_im_context_focus_in) {
        G.gtk_im_context_focus_in(f->im_ctx);
    }
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_FOCUS_IN;
    ev.win_id = f->id;
    push_event(&ev);
    return 0;
}

static gboolean on_focus_out_cb(GtkWidget *widget, void *ev_raw, void *user_data) {
    (void)widget; (void)ev_raw;
    BmPgtkFrame *f = (BmPgtkFrame *)user_data;
    if (!f || !f->alive) return 0;
    f->focused = 0;
    if (f->im_ctx && G.gtk_im_context_focus_out) {
        G.gtk_im_context_focus_out(f->im_ctx);
    }
    BmPgtkEvent ev;
    memset(&ev, 0, sizeof(ev));
    ev.kind = BM_PGTK_EV_FOCUS_OUT;
    ev.win_id = f->id;
    push_event(&ev);
    return 0;
}

// --- Public Blood FFI Entrypoints (`bm_abi_pgtk_*`) ---

#define LOAD_SYM(handle, field, name) \
    do { G.field = dlsym((handle), (name)); if (!G.field) return -2; } while (0)
#define LOAD_OPT(handle, field, name) \
    do { G.field = dlsym((handle), (name)); } while (0)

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

        LOAD_SYM(G.h_gtk, gtk_init_check, "gtk_init_check");
        LOAD_SYM(G.h_gtk, gtk_window_new, "gtk_window_new");
        LOAD_SYM(G.h_gtk, gtk_window_set_title, "gtk_window_set_title");
        LOAD_SYM(G.h_gtk, gtk_window_set_default_size, "gtk_window_set_default_size");
        LOAD_SYM(G.h_gtk, gtk_window_resize, "gtk_window_resize");
        LOAD_SYM(G.h_gtk, gtk_window_move, "gtk_window_move");
        LOAD_SYM(G.h_gtk, gtk_window_present, "gtk_window_present");
        LOAD_SYM(G.h_gtk, gtk_window_set_decorated, "gtk_window_set_decorated");
        LOAD_SYM(G.h_gtk, gtk_window_set_accept_focus, "gtk_window_set_accept_focus");
        LOAD_SYM(G.h_gtk, gtk_window_set_transient_for, "gtk_window_set_transient_for");
        LOAD_OPT(G.h_gtk, gtk_window_set_skip_taskbar_hint, "gtk_window_set_skip_taskbar_hint");
        LOAD_OPT(G.h_gtk, gtk_window_set_skip_pager_hint, "gtk_window_set_skip_pager_hint");
        LOAD_SYM(G.h_gtk, gtk_drawing_area_new, "gtk_drawing_area_new");
        LOAD_SYM(G.h_gtk, gtk_container_add, "gtk_container_add");
        LOAD_SYM(G.h_gtk, gtk_widget_show_all, "gtk_widget_show_all");
        LOAD_SYM(G.h_gtk, gtk_widget_hide, "gtk_widget_hide");
        LOAD_SYM(G.h_gtk, gtk_widget_destroy, "gtk_widget_destroy");
        LOAD_SYM(G.h_gtk, gtk_widget_set_can_focus, "gtk_widget_set_can_focus");
        LOAD_SYM(G.h_gtk, gtk_widget_grab_focus, "gtk_widget_grab_focus");
        LOAD_SYM(G.h_gtk, gtk_widget_add_events, "gtk_widget_add_events");
        LOAD_SYM(G.h_gtk, gtk_widget_queue_draw, "gtk_widget_queue_draw");
        LOAD_SYM(G.h_gtk, gtk_widget_get_allocated_width, "gtk_widget_get_allocated_width");
        LOAD_SYM(G.h_gtk, gtk_widget_get_allocated_height, "gtk_widget_get_allocated_height");
        LOAD_OPT(G.h_gtk, gtk_widget_get_scale_factor, "gtk_widget_get_scale_factor");
        LOAD_SYM(G.h_gtk, gtk_widget_get_window, "gtk_widget_get_window");
        LOAD_SYM(G.h_gtk, gtk_widget_get_pango_context, "gtk_widget_get_pango_context");
        LOAD_OPT(G.h_gtk, gtk_im_multicontext_new, "gtk_im_multicontext_new");
        LOAD_OPT(G.h_gtk, gtk_im_context_set_client_window, "gtk_im_context_set_client_window");
        LOAD_OPT(G.h_gtk, gtk_im_context_focus_in, "gtk_im_context_focus_in");
        LOAD_OPT(G.h_gtk, gtk_im_context_focus_out, "gtk_im_context_focus_out");
        LOAD_OPT(G.h_gtk, gtk_im_context_filter_keypress, "gtk_im_context_filter_keypress");
        LOAD_OPT(G.h_gtk, gtk_clipboard_get, "gtk_clipboard_get");
        LOAD_OPT(G.h_gtk, gtk_clipboard_set_text, "gtk_clipboard_set_text");
        LOAD_OPT(G.h_gtk, gtk_clipboard_wait_for_text, "gtk_clipboard_wait_for_text");
        LOAD_OPT(G.h_gtk, gtk_clipboard_clear, "gtk_clipboard_clear");

        LOAD_SYM(G.h_gdk, gdk_display_get_default, "gdk_display_get_default");
        LOAD_OPT(G.h_gdk, gdk_display_get_name, "gdk_display_get_name");
        LOAD_OPT(G.h_gdk, gdk_display_get_primary_monitor, "gdk_display_get_primary_monitor");
        LOAD_OPT(G.h_gdk, gdk_display_get_monitor, "gdk_display_get_monitor");
        LOAD_OPT(G.h_gdk, gdk_monitor_get_geometry, "gdk_monitor_get_geometry");
        LOAD_OPT(G.h_gdk, gdk_monitor_get_scale_factor, "gdk_monitor_get_scale_factor");
        LOAD_OPT(G.h_gdk, gdk_atom_intern_static_string, "gdk_atom_intern_static_string");
        LOAD_OPT(G.h_gdk, gdk_keyval_to_unicode, "gdk_keyval_to_unicode");
        LOAD_OPT(G.h_gdk, gdk_cairo_set_source_pixbuf, "gdk_cairo_set_source_pixbuf");

        LOAD_SYM(G.h_gobj, g_signal_connect_data, "g_signal_connect_data");
        LOAD_SYM(G.h_gobj, g_object_unref, "g_object_unref");
        LOAD_SYM(G.h_glib, g_free, "g_free");
        LOAD_SYM(G.h_glib, g_main_context_iteration, "g_main_context_iteration");
        LOAD_SYM(G.h_glib, g_main_context_pending, "g_main_context_pending");

        LOAD_SYM(G.h_cairo, cairo_image_surface_create, "cairo_image_surface_create");
        LOAD_SYM(G.h_cairo, cairo_surface_destroy, "cairo_surface_destroy");
        LOAD_SYM(G.h_cairo, cairo_create, "cairo_create");
        LOAD_SYM(G.h_cairo, cairo_destroy, "cairo_destroy");
        LOAD_SYM(G.h_cairo, cairo_set_source_rgb, "cairo_set_source_rgb");
        LOAD_SYM(G.h_cairo, cairo_set_source_rgba, "cairo_set_source_rgba");
        LOAD_SYM(G.h_cairo, cairo_set_source_surface, "cairo_set_source_surface");
        LOAD_SYM(G.h_cairo, cairo_rectangle, "cairo_rectangle");
        LOAD_SYM(G.h_cairo, cairo_fill, "cairo_fill");
        LOAD_SYM(G.h_cairo, cairo_stroke, "cairo_stroke");
        LOAD_SYM(G.h_cairo, cairo_set_line_width, "cairo_set_line_width");
        LOAD_SYM(G.h_cairo, cairo_paint, "cairo_paint");
        LOAD_SYM(G.h_cairo, cairo_move_to, "cairo_move_to");
        LOAD_SYM(G.h_cairo, cairo_save, "cairo_save");
        LOAD_SYM(G.h_cairo, cairo_restore, "cairo_restore");
        LOAD_SYM(G.h_cairo, cairo_clip, "cairo_clip");
        LOAD_SYM(G.h_cairo, cairo_scale, "cairo_scale");

        LOAD_SYM(G.h_pango, pango_font_description_from_string, "pango_font_description_from_string");
        LOAD_SYM(G.h_pango, pango_font_description_free, "pango_font_description_free");
        LOAD_SYM(G.h_pango, pango_context_get_metrics, "pango_context_get_metrics");
        LOAD_SYM(G.h_pango, pango_font_metrics_get_approximate_char_width, "pango_font_metrics_get_approximate_char_width");
        LOAD_SYM(G.h_pango, pango_font_metrics_get_ascent, "pango_font_metrics_get_ascent");
        LOAD_SYM(G.h_pango, pango_font_metrics_get_descent, "pango_font_metrics_get_descent");
        LOAD_SYM(G.h_pango, pango_font_metrics_unref, "pango_font_metrics_unref");
        LOAD_SYM(G.h_pangocairo, pango_cairo_create_layout, "pango_cairo_create_layout");
        LOAD_SYM(G.h_pango, pango_layout_set_font_description, "pango_layout_set_font_description");
        LOAD_SYM(G.h_pango, pango_layout_set_text, "pango_layout_set_text");
        LOAD_SYM(G.h_pango, pango_layout_set_attributes, "pango_layout_set_attributes");
        LOAD_OPT(G.h_pango, pango_layout_get_pixel_size, "pango_layout_get_pixel_size");
        LOAD_SYM(G.h_pangocairo, pango_cairo_show_layout, "pango_cairo_show_layout");
        LOAD_SYM(G.h_pango, pango_attr_list_new, "pango_attr_list_new");
        LOAD_SYM(G.h_pango, pango_attr_list_unref, "pango_attr_list_unref");
        LOAD_SYM(G.h_pango, pango_attr_list_insert, "pango_attr_list_insert");
        LOAD_SYM(G.h_pango, pango_attr_weight_new, "pango_attr_weight_new");
        LOAD_SYM(G.h_pango, pango_attr_style_new, "pango_attr_style_new");
        LOAD_SYM(G.h_pango, pango_attr_underline_new, "pango_attr_underline_new");
        LOAD_SYM(G.h_pango, pango_attr_strikethrough_new, "pango_attr_strikethrough_new");

        if (G.h_pixbuf) {
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_loader_new, "gdk_pixbuf_loader_new");
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_loader_write, "gdk_pixbuf_loader_write");
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_loader_close, "gdk_pixbuf_loader_close");
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_loader_get_pixbuf, "gdk_pixbuf_loader_get_pixbuf");
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_get_width, "gdk_pixbuf_get_width");
            LOAD_OPT(G.h_pixbuf, gdk_pixbuf_get_height, "gdk_pixbuf_get_height");
        }
        G.loaded = 1;
    }

    int argc = 1;
    char arg0[] = "bloodmacs";
    char *argv_arr[2] = { arg0, NULL };
    char **argv = argv_arr;
    if (!G.gtk_init_check(&argc, &argv)) {
        return -3;
    }
    G.is_wayland = (wl && wl[0]) ? 1 : 0;
    G.initialized = 1;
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
    GdkDisplay *disp = G.gdk_display_get_default();
    if (disp && G.gdk_monitor_get_geometry) {
        GdkMonitor *mon = G.gdk_display_get_primary_monitor ? G.gdk_display_get_primary_monitor(disp) : NULL;
        if (!mon && G.gdk_display_get_monitor) mon = G.gdk_display_get_monitor(disp, 0);
        if (mon) {
            BmGdkRect rect = { 0, 0, 1920, 1080 };
            G.gdk_monitor_get_geometry(mon, &rect);
            if (rect.width > 0) w = rect.width;
            if (rect.height > 0) h = rect.height;
            if (G.gdk_monitor_get_scale_factor) {
                int s = G.gdk_monitor_get_scale_factor(mon);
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

    // GTK_WINDOW_TOPLEVEL = 0, GTK_WINDOW_POPUP = 1
    int wtype = (parent_id > 0 && no_accept_focus) ? 1 : 0;
    f->window = G.gtk_window_new(wtype);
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
    G.gtk_window_set_title(f->window, title_buf);
    G.gtk_window_set_default_size(f->window, f->width_px, f->height_px);
    if (undecorated || parent_id > 0) {
        G.gtk_window_set_decorated(f->window, 0);
    }
    if (no_accept_focus) {
        G.gtk_window_set_accept_focus(f->window, 0);
    }
    if (parent_id > 0) {
        BmPgtkFrame *pf = find_frame(parent_id);
        if (pf && pf->window) {
            G.gtk_window_set_transient_for(f->window, pf->window);
        }
        if (G.gtk_window_set_skip_taskbar_hint) G.gtk_window_set_skip_taskbar_hint(f->window, 1);
        if (G.gtk_window_set_skip_pager_hint) G.gtk_window_set_skip_pager_hint(f->window, 1);
    }

    f->darea = G.gtk_drawing_area_new();
    G.gtk_widget_set_can_focus(f->darea, 1);
    G.gtk_widget_add_events(f->window, BM_GDK_ALL_EVENTS_MASK);
    G.gtk_widget_add_events(f->darea, BM_GDK_ALL_EVENTS_MASK);
    G.gtk_container_add(f->window, f->darea);

    f->font_desc = G.pango_font_description_from_string("Monospace 11");
    if (G.gtk_im_multicontext_new) {
        f->im_ctx = G.gtk_im_multicontext_new();
        if (f->im_ctx) {
            G.g_signal_connect_data(f->im_ctx, "commit", (GCallback)on_im_commit_cb, f, NULL, 0);
        }
    }

    G.g_signal_connect_data(f->darea, "draw", (GCallback)on_draw_cb, f, NULL, 0);
    G.g_signal_connect_data(f->window, "configure-event", (GCallback)on_configure_cb, f, NULL, 0);
    G.g_signal_connect_data(f->window, "delete-event", (GCallback)on_delete_cb, f, NULL, 0);
    G.g_signal_connect_data(f->window, "key-press-event", (GCallback)on_key_press_cb, f, NULL, 0);
    G.g_signal_connect_data(f->darea, "button-press-event", (GCallback)on_button_press_cb, f, NULL, 0);
    G.g_signal_connect_data(f->darea, "button-release-event", (GCallback)on_button_release_cb, f, NULL, 0);
    G.g_signal_connect_data(f->darea, "motion-notify-event", (GCallback)on_motion_cb, f, NULL, 0);
    G.g_signal_connect_data(f->darea, "scroll-event", (GCallback)on_scroll_cb, f, NULL, 0);
    G.g_signal_connect_data(f->window, "focus-in-event", (GCallback)on_focus_in_cb, f, NULL, 0);
    G.g_signal_connect_data(f->window, "focus-out-event", (GCallback)on_focus_out_cb, f, NULL, 0);

    G.gtk_widget_show_all(f->window);
    if (!no_accept_focus) {
        G.gtk_widget_grab_focus(f->darea);
    }
    if (f->im_ctx && G.gtk_im_context_set_client_window) {
        GdkWindow *gw = G.gtk_widget_get_window(f->window);
        if (gw) G.gtk_im_context_set_client_window(f->im_ctx, gw);
    }

    // Pump initial Wayland/X11 realize events so widget dimensions and Pango context are live
    for (int k = 0; k < 8 && G.g_main_context_pending(NULL); k++) {
        G.g_main_context_iteration(NULL, 0);
    }
    refresh_font_metrics(f);
    if (G.gtk_widget_get_scale_factor) {
        int sc = G.gtk_widget_get_scale_factor(f->window);
        if (sc >= 1) f->scale = sc;
    }
    ensure_surface(f);
    return f->id;
}

int32_t bm_abi_pgtk_destroy_frame(int32_t win_id) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    f->alive = 0;
    if (f->cr) { G.cairo_destroy(f->cr); f->cr = NULL; }
    if (f->surface) { G.cairo_surface_destroy(f->surface); f->surface = NULL; }
    if (f->font_desc) { G.pango_font_description_free(f->font_desc); f->font_desc = NULL; }
    if (f->im_ctx) {
        if (G.gtk_im_context_set_client_window) {
            G.gtk_im_context_set_client_window(f->im_ctx, NULL);
        }
        G.g_object_unref(f->im_ctx);
        f->im_ctx = NULL;
    }
    if (f->window) { G.gtk_widget_destroy(f->window); f->window = NULL; f->darea = NULL; }
    for (int k = 0; k < 4 && G.g_main_context_pending(NULL); k++) {
        G.g_main_context_iteration(NULL, 0);
    }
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
    G.gtk_window_set_title(f->window, buf);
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
    PangoFontDescription *nd = G.pango_font_description_from_string(buf);
    if (!nd) return -2;
    if (f->font_desc) G.pango_font_description_free(f->font_desc);
    f->font_desc = nd;
    refresh_font_metrics(f);
    return 0;
}

int32_t bm_abi_pgtk_resize_frame(int32_t win_id, int32_t width_px, int32_t height_px) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window || width_px <= 0 || height_px <= 0) return -1;
    f->width_px = width_px;
    f->height_px = height_px;
    G.gtk_window_resize(f->window, width_px, height_px);
    ensure_surface(f);
    return 0;
}

int32_t bm_abi_pgtk_move_frame(int32_t win_id, int32_t x, int32_t y) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    G.gtk_window_move(f->window, x, y);
    return 0;
}

int32_t bm_abi_pgtk_raise_frame(int32_t win_id) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    G.gtk_window_present(f->window);
    return 0;
}

int32_t bm_abi_pgtk_set_visible(int32_t win_id, int32_t visible) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->window) return -1;
    f->visible = visible ? 1 : 0;
    if (visible) G.gtk_widget_show_all(f->window);
    else G.gtk_widget_hide(f->window);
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
    if (f->darea) {
        int aw = G.gtk_widget_get_allocated_width(f->darea);
        int ah = G.gtk_widget_get_allocated_height(f->darea);
        if (aw > 1 && ah > 1) {
            f->width_px = aw;
            f->height_px = ah;
        }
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
    G.cairo_set_source_rgb(cr, r, g, b);
}

int32_t bm_abi_pgtk_begin_frame(int32_t win_id, uint32_t bg_rgb) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    ensure_surface(f);
    if (!f->surface) return -2;
    if (f->cr) G.cairo_destroy(f->cr);
    f->cr = G.cairo_create(f->surface);
    if (!f->cr) return -3;
    set_rgb24(f->cr, bg_rgb);
    G.cairo_paint(f->cr);
    return 0;
}

int32_t bm_abi_pgtk_fill_rect(int32_t win_id, int32_t x, int32_t y, int32_t w, int32_t h, uint32_t rgb) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr) return -1;
    set_rgb24(f->cr, rgb);
    G.cairo_rectangle(f->cr, (double)x, (double)y, (double)w, (double)h);
    G.cairo_fill(f->cr);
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

    PangoLayout *layout = G.pango_cairo_create_layout(f->cr);
    if (!layout) return -2;
    if (f->font_desc) G.pango_layout_set_font_description(layout, f->font_desc);
    G.pango_layout_set_text(layout, (const char *)utf8_ptr, (int)utf8_len);

    if ((style_flags & (BM_STYLE_HAS_BG | BM_STYLE_INVERSE)) != 0) {
        int bg_w = (int)utf8_len * f->char_w;
        int bg_h = f->char_h;
        if (G.pango_layout_get_pixel_size) {
            int pw = 0, ph = 0;
            G.pango_layout_get_pixel_size(layout, &pw, &ph);
            if (pw > 0) bg_w = pw;
            if (ph > bg_h) bg_h = ph;
        }
        set_rgb24(f->cr, eff_bg);
        G.cairo_rectangle(f->cr, (double)x, (double)y, (double)bg_w, (double)bg_h);
        G.cairo_fill(f->cr);
    }

    if ((style_flags & (BM_STYLE_BOLD | BM_STYLE_ITALIC | BM_STYLE_UNDERLINE | BM_STYLE_STRIKE)) != 0) {
        PangoAttrList *attrs = G.pango_attr_list_new();
        if (attrs) {
            if (style_flags & BM_STYLE_BOLD)
                G.pango_attr_list_insert(attrs, G.pango_attr_weight_new(BM_PANGO_WEIGHT_BOLD));
            if (style_flags & BM_STYLE_ITALIC)
                G.pango_attr_list_insert(attrs, G.pango_attr_style_new(BM_PANGO_STYLE_ITALIC));
            if (style_flags & BM_STYLE_UNDERLINE)
                G.pango_attr_list_insert(attrs, G.pango_attr_underline_new(BM_PANGO_UNDERLINE_SINGLE));
            if (style_flags & BM_STYLE_STRIKE)
                G.pango_attr_list_insert(attrs, G.pango_attr_strikethrough_new(1));
            G.pango_layout_set_attributes(layout, attrs);
            G.pango_attr_list_unref(attrs);
        }
    }

    set_rgb24(f->cr, eff_fg);
    G.cairo_move_to(f->cr, (double)x, (double)y);
    G.pango_cairo_show_layout(f->cr, layout);
    G.g_object_unref(layout);
    return 0;
}

int32_t bm_abi_pgtk_draw_cursor(int32_t win_id, int32_t x, int32_t y, int32_t w, int32_t h, uint32_t rgb, int32_t style) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f || !f->cr) return -1;
    set_rgb24(f->cr, rgb);
    if (style == 1) {
        // Bar cursor (vertical line)
        G.cairo_rectangle(f->cr, (double)x, (double)y, 2.0, (double)h);
        G.cairo_fill(f->cr);
    } else if (style == 2) {
        // Hbar cursor (underline)
        G.cairo_rectangle(f->cr, (double)x, (double)(y + h - 2), (double)w, 2.0);
        G.cairo_fill(f->cr);
    } else if (style == 3) {
        // Hollow box (unfocused frame)
        G.cairo_set_line_width(f->cr, 1.0);
        G.cairo_rectangle(f->cr, (double)x + 0.5, (double)y + 0.5, (double)w - 1.0, (double)h - 1.0);
        G.cairo_stroke(f->cr);
    } else {
        // Solid box (semi-transparent so glyph remains legible)
        double r = ((rgb >> 16) & 0xFFu) / 255.0;
        double g = ((rgb >> 8) & 0xFFu) / 255.0;
        double b = (rgb & 0xFFu) / 255.0;
        G.cairo_set_source_rgba(f->cr, r, g, b, 0.72);
        G.cairo_rectangle(f->cr, (double)x, (double)y, (double)w, (double)h);
        G.cairo_fill(f->cr);
    }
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
    if (!G.gdk_pixbuf_loader_new || !G.gdk_cairo_set_source_pixbuf) return -2;
    GdkPixbufLoader *loader = G.gdk_pixbuf_loader_new();
    if (!loader) return -3;
    // Pass NULL for GError** so corrupt image data never allocates or leaks a GLib GError
    gboolean ok = G.gdk_pixbuf_loader_write(loader, data_ptr, (size_t)data_len, NULL);
    if (ok) ok = G.gdk_pixbuf_loader_close(loader, NULL);
    else (void)G.gdk_pixbuf_loader_close(loader, NULL);
    if (!ok) {
        G.g_object_unref(loader);
        return -4;
    }
    GdkPixbuf *pb = G.gdk_pixbuf_loader_get_pixbuf(loader);
    if (!pb) {
        G.g_object_unref(loader);
        return -5;
    }
    int pw = G.gdk_pixbuf_get_width(pb);
    int ph = G.gdk_pixbuf_get_height(pb);
    if (out_w) *out_w = pw;
    if (out_h) *out_h = ph;
    double sx = 1.0, sy = 1.0;
    if (max_w > 0 && pw > max_w) sx = (double)max_w / (double)pw;
    if (max_h > 0 && ph > max_h) sy = (double)max_h / (double)ph;
    double s = sx < sy ? sx : sy;
    G.cairo_save(f->cr);
    G.cairo_scale(f->cr, s, s);
    G.gdk_cairo_set_source_pixbuf(f->cr, pb, (double)x / s, (double)y / s);
    G.cairo_paint(f->cr);
    G.cairo_restore(f->cr);
    G.g_object_unref(loader);
    return 0;
}

int32_t bm_abi_pgtk_end_frame(int32_t win_id) {
    BmPgtkFrame *f = find_frame(win_id);
    if (!f) return -1;
    if (f->cr) {
        G.cairo_destroy(f->cr);
        f->cr = NULL;
    }
    if (f->darea) {
        G.gtk_widget_queue_draw(f->darea);
    }
    for (int k = 0; k < 8 && G.g_main_context_pending(NULL); k++) {
        G.g_main_context_iteration(NULL, 0);
    }
    return 0;
}

// --- Event Polling & Clipboard ---

static int64_t monotonic_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000LL + (int64_t)(ts.tv_nsec / 1000000LL);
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
        int pumped = 0;
        while (G.g_main_context_pending(NULL)) {
            G.g_main_context_iteration(NULL, 0);
            pumped = 1;
            if (g_ev_head != g_ev_tail) break;
        }
        if (g_ev_head != g_ev_tail) break;
        if (timeout_ms <= 0 || monotonic_ms() >= deadline) {
            return 0;
        }
        if (!pumped) {
            struct timespec sl = { 0, 4000000L }; // 4 ms slice so Lisp timers & subprocesses stay responsive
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

int32_t bm_abi_pgtk_set_clipboard(int32_t sel_kind, const uint8_t *ptr, uint64_t len) {
    if (!G.initialized || !G.gtk_clipboard_get || !G.gtk_clipboard_set_text || !G.gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.gtk_clipboard_get(atom);
    if (!cb) return -2;
    G.gtk_clipboard_set_text(cb, ptr ? (const char *)ptr : "", (gint)len);
    return 0;
}

int32_t bm_abi_pgtk_get_clipboard(int32_t sel_kind, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!G.initialized || !G.gtk_clipboard_get || !G.gtk_clipboard_wait_for_text || !G.gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.gtk_clipboard_get(atom);
    if (!cb) return -2;
    char *txt = G.gtk_clipboard_wait_for_text(cb);
    if (!txt) return 0;
    size_t n = strlen(txt);
    if (n > (size_t)out_cap) n = (size_t)out_cap;
    if (out_buf && n > 0) memcpy(out_buf, txt, n);
    if (out_len) *out_len = (uint64_t)n;
    G.g_free(txt);
    return 1;
}

int32_t bm_abi_pgtk_clear_clipboard(int32_t sel_kind) {
    if (!G.initialized || !G.gtk_clipboard_get || !G.gtk_clipboard_clear || !G.gdk_atom_intern_static_string) {
        return -1;
    }
    GdkAtom atom = G.gdk_atom_intern_static_string(sel_kind == 1 ? "PRIMARY" : "CLIPBOARD");
    GtkClipboard *cb = G.gtk_clipboard_get(atom);
    if (!cb) return -2;
    G.gtk_clipboard_clear(cb);
    return 0;
}

int32_t bm_abi_pgtk_set_im_enabled(int32_t enabled) {
    g_im_enabled = enabled ? 1 : 0;
    return 0;
}

// =========================================================================
// Real Linux Fontconfig System Font Enumeration (`font-family-list`)
// Works in --batch, -nw, AND GUI via lazy dlopen("libfontconfig.so.1").
// =========================================================================

typedef void FcConfig;
typedef void FcPattern;
typedef void FcObjectSet;
typedef struct { int nfont; int sfont; FcPattern **fonts; } BmFcFontSet;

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
            FcConfig *(*fc_init_load)(void) = (FcConfig *(*)(void))dlsym(h_fc, "FcInitLoadConfigAndFonts");
            FcPattern *(*fc_pat_create)(void) = (FcPattern *(*)(void))dlsym(h_fc, "FcPatternCreate");
            void (*fc_pat_destroy)(FcPattern *) = (void (*)(FcPattern *))dlsym(h_fc, "FcPatternDestroy");
            FcObjectSet *(*fc_os_create)(void) = (FcObjectSet *(*)(void))dlsym(h_fc, "FcObjectSetCreate");
            int (*fc_os_add)(FcObjectSet *, const char *) = (int (*)(FcObjectSet *, const char *))dlsym(h_fc, "FcObjectSetAdd");
            void (*fc_os_destroy)(FcObjectSet *) = (void (*)(FcObjectSet *))dlsym(h_fc, "FcObjectSetDestroy");
            BmFcFontSet *(*fc_font_list)(FcConfig *, FcPattern *, FcObjectSet *) =
                (BmFcFontSet *(*)(FcConfig *, FcPattern *, FcObjectSet *))dlsym(h_fc, "FcFontList");
            void (*fc_fs_destroy)(BmFcFontSet *) = (void (*)(BmFcFontSet *))dlsym(h_fc, "FcFontSetDestroy");
            int (*fc_pat_get_str)(const FcPattern *, const char *, int, unsigned char **) =
                (int (*)(const FcPattern *, const char *, int, unsigned char **))dlsym(h_fc, "FcPatternGetString");

            if (fc_init_load && fc_pat_create && fc_pat_destroy && fc_os_create && fc_os_add &&
                fc_os_destroy && fc_font_list && fc_fs_destroy && fc_pat_get_str) {
                FcConfig *cfg = fc_init_load();
                FcPattern *pat = fc_pat_create();
                FcObjectSet *os = fc_os_create();
                if (pat && os) {
                    fc_os_add(os, "family");
                    BmFcFontSet *fs = fc_font_list(cfg, pat, os);
                    if (fs && fs->nfont > 0 && fs->fonts) {
                        const char **names = (const char **)malloc((size_t)fs->nfont * sizeof(const char *));
                        size_t n_names = 0;
                        if (names) {
                            for (int i = 0; i < fs->nfont; i++) {
                                unsigned char *fam = NULL;
                                if (fc_pat_get_str(fs->fonts[i], "family", 0, &fam) == 0 && fam && fam[0] != '\0') {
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
                    if (fs) fc_fs_destroy(fs);
                }
                if (os) fc_os_destroy(os);
                if (pat) fc_pat_destroy(pat);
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
