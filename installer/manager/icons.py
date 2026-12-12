"""Consistent local vector navigation marks; no runtime assets."""

def draw_nav_icon(canvas, page, color):
    """Small vector marks avoid downloaded assets and missing icon fonts."""
    canvas.delete("all")
    line = {"fill": color, "width": 1.5}
    box = {"outline": color, "width": 1.5}
    if page == "Overview":
        for x, y in ((2, 2), (11, 2), (2, 11), (11, 11)):
            canvas.create_rectangle(x, y, x+5, y+5, **box)
    elif page == "Devices":
        canvas.create_rectangle(2, 2, 18, 13, **box)
        canvas.create_line(10, 13, 10, 17, **line)
        canvas.create_line(6, 18, 14, 18, **line)
    elif page == "Installation":
        canvas.create_line(10, 2, 10, 13, **line)
        canvas.create_line(5, 9, 10, 14, 15, 9, **line)
        canvas.create_line(2, 13, 2, 18, 18, 18, 18, 13, **line)
    elif page == "Files":
        canvas.create_polygon(2, 5, 2, 17, 18, 17, 18, 6, 10, 6, 8, 3, 2, 3,
                              fill="", **box)
    elif page == "Terminal":
        canvas.create_line(3, 5, 8, 10, 3, 15, **line)
        canvas.create_line(11, 15, 17, 15, **line)
    elif page == "Services":
        for y, x in ((4, 7), (10, 13), (16, 7)):
            canvas.create_line(2, y, 18, y, **line)
            canvas.create_oval(x-2, y-2, x+2, y+2, fill=canvas["background"], **box)
    elif page == "Backup":
        canvas.create_rectangle(2, 10, 18, 18, **box)
        canvas.create_line(10, 2, 10, 13, **line)
        canvas.create_line(6, 6, 10, 2, 14, 6, **line)
    elif page == "Updates":
        canvas.create_arc(3, 3, 17, 17, start=35, extent=290, style="arc", **box)
        canvas.create_line(12, 2, 18, 3, 17, 9, **line)
    elif page == "Diagnostics":
        canvas.create_line(1, 11, 5, 11, 8, 4, 12, 17, 15, 10, 19, 10, **line)
    else:
        canvas.create_oval(4, 4, 16, 16, **box)
        canvas.create_oval(8, 8, 12, 12, **box)
        for points in ((10, 1, 10, 4), (10, 16, 10, 19), (1, 10, 4, 10),
                       (16, 10, 19, 10), (3, 3, 5, 5), (15, 15, 17, 17),
                       (3, 17, 5, 15), (15, 5, 17, 3)):
            canvas.create_line(*points, **line)
