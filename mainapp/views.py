from django.shortcuts import render, HttpResponseRedirect, get_object_or_404, HttpResponse
from mainapp.models import Draw, UserDraw, Polygons
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from .forms import NewDrawForm
from django.template.loader import render_to_string
from django.http import JsonResponse
import json
from django.urls import reverse
from django.template.context_processors import csrf
from .postgres_export import (
    points_from_azimuth_distances,
    send_linestring_to_postgres,
    delete_draw_from_postgres,
)


@login_required
def index(request):
    context = {
        "page_title":  "Главная",
        "blueprints": request.user.user_draw.all(),
    }
    return render(request, 'mainapp/index.html', context)


@login_required
def draw_add(request):
    if request.method == 'POST':
        form = NewDrawForm(data=request.POST)
        if form.is_valid():
            add_draw = Draw(name=request.POST['name'],
                            forestry=request.POST['forestry'],
                            quarter=request.POST['quarter'],
                            letter=request.POST['letter'])
            add_draw.save()
            user_draw = UserDraw(user=request.user,
                                 draw=add_draw,
                                 add_datetime=timezone.now())
            user_draw.save()

            polygon_add(add_draw)

            return HttpResponseRedirect(reverse('main:index'))
    else:
        form = NewDrawForm()

    context = {
        "page_title": "Новый чертёж",
        'form': form,
    }
    return render(request, 'mainapp/draw_add.html', context)


@login_required
def draw_delete(request, pk):
    object = get_object_or_404(UserDraw, pk=pk).draw
    get_object_or_404(Draw, pk=object.pk).delete()

    return HttpResponseRedirect(request.META.get('HTTP_REFERER'))


@login_required
def draw(request, pk):
    get_draw = get_object_or_404(UserDraw, pk=pk).draw
    get_polygons = Polygons.objects.filter(pk=get_draw.pk)
    if get_polygons:
        coordinates = get_polygons[0].coordinates.split(',')
    else:
        coordinates = "0,0"

    context = {
        "page_title": get_draw.name,
        "pk": pk,
        "coordinates": coordinates,
    }
    return render(request, 'mainapp/draw.html', context)


def polygon_add(draw, polygon_name='основной', operating=True):
    """
    operating=True - эксплуатационная площадь
    operating=False - не эксплуатационная площадь
    """

    new_polygon = Polygons(draw=draw,
                           name=polygon_name,
                           coordinates='0,0',
                           operating=operating)
    new_polygon.save()


@login_required
def draw_update(request, pk):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' and request.GET:
        coordinates = request.GET.get('coordinates')
        j_coordinates = json.loads(coordinates)
        data = list_to_string(j_coordinates)

        user_draw = get_object_or_404(UserDraw, pk=pk)
        draw_pk = user_draw.draw.pk
        new_coordinate = get_object_or_404(Polygons, pk=draw_pk)
        new_coordinate.coordinates = data
        new_coordinate.save()

    return HttpResponseRedirect(request.META.get('HTTP_REFERER'))


def list_to_string(my_list):
    one_list = []
    for elem in my_list:
        one_list.append(str(elem[0]))
        one_list.append(str(elem[1]))

    result = ''
    for elem in one_list:
        if result == '':
            result += elem
        else:
            result += (',' + elem)
    return result


@login_required
def draw_send(request, pk):
    """Принимает POST с JSON-массивом пар [азимут_град, расстояние_м], считает UTM и отправляет в PostgreSQL."""
    user_draw = get_object_or_404(UserDraw, pk=pk)
    if user_draw.user_id != request.user.pk:
        return HttpResponseRedirect(reverse('main:index'))
    draw = user_draw.draw
    draw_name = draw.name

    if request.method != 'POST':
        return HttpResponseRedirect(reverse('main:draw', kwargs={'pk': pk}))

    points_json = request.POST.get('points') or request.body
    if isinstance(points_json, bytes):
        points_json = points_json.decode('utf-8')
    try:
        pairs = json.loads(points_json)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'message': 'Неверный формат points'}, status=400)

    if not pairs or not isinstance(pairs, list):
        return JsonResponse({'ok': False, 'message': 'Нет данных (пары угол, расстояние в м)'}, status=400)

    # Пары [азимут_град, расстояние_м]; в форме угол как в main.js — мат. угол, 0 = восток. Для азимута 0 = север: азимут = 90 - угол
    # В main.js: angle в градусах, 0° даёт sin(0)=0, cos(0)=1 => x=0, y=-dist => север. Значит угол в форме уже азимут (0=север, 90=восток).
    utm_points = points_from_azimuth_distances(pairs)
    result = send_linestring_to_postgres(
        utm_points, draw_name=draw_name, draw_id=draw.pk
    )

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse(result)
    if result.get('ok'):
        return HttpResponseRedirect(reverse('main:draw', kwargs={'pk': pk}))
    return HttpResponseRedirect(reverse('main:draw', kwargs={'pk': pk}))


@login_required
def draw_delete_from_postgres(request, pk):
    """Удаляет объект только из PostgreSQL; в SQLite чертёж остаётся."""
    user_draw = get_object_or_404(UserDraw, pk=pk)
    if user_draw.user_id != request.user.pk:
        return HttpResponseRedirect(reverse('main:index'))
    draw = user_draw.draw
    if request.method == 'POST':
        delete_draw_from_postgres(draw.pk)
    return HttpResponseRedirect(reverse('main:draw', kwargs={'pk': pk}))
