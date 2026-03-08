output = document.getElementById('0');

function getDrawInputs() {
  return document.querySelectorAll('.input-data input[type="text"]');
}


window.onload = function() {
  let btn = $("#btn-save");
  const pk = btn.data('pk');

  btn.click(function () {
    let coordinates = JSON.stringify(getInputData(getDrawInputs()));

    $.ajax({
      type: "GET",
      // dataType: 'json',
      url: '/draw-update/' + pk + '/',
      data: {
          'coordinates': coordinates,
        // 'csrfmiddlewaretoken': CSRF_TOKEN
      },
      success: function(data) {
        console.log('куда то попали');
        console.log(data);
      },

      error: function (xhr, status, error) {
          console.log(error);
      }
    })
  });

  // Отправить: пары (угол°, расстояние м) на бэкенд для расчёта UTM и экспорта в PostgreSQL
  $("#form-send").on("submit", function () {
    var pairs = getInputData(getDrawInputs());
    if (pairs.length === 0) {
      alert("Введите хотя бы одну пару «Угол» и «Расстояние» (расстояние в метрах).");
      return false;
    }
    document.getElementById("send-points").value = JSON.stringify(pairs);
    return true;
  });
};

// window.onload = function() {
//   $("#btn-save").click(function () {
//     let coordinates = JSON.stringify(getInputData(inputs));
//     $.ajax({
//       type: "POST",
//       dataType: 'json',
//       url: '/draw/add/',
//       data: {
//           'coordinates': coordinates,
//           csrfmiddlewaretoken: $("input[name=csrfmiddlewaretoken]").val()
//       },
//       success: function(data) {
//         // window.history.replaceState(state, title, url);
//         console.log('куда то попали');
//         console.log(data);
//
//         // $(`.draw/${pk}`)
//       },
//
//       error: function (xhr, status, error) {
//           console.log(error);
//       }
//     })
//   })
// };




var drawInputs = getDrawInputs();
if (drawInputs.length && drawInputs[0].value) {
  start();
} else {
  var canvas = document.getElementById('c1');
  if (canvas) {
    var ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, 1000, 1000);
    drawGrid(ctx);
  }
}

$('.input-data').on('change', 'input', function () {
  start();
});

function start() {
  var inputs = getDrawInputs();
  checkerCells(inputs);
  inputs = getDrawInputs();
  const inputDate = getInputData(inputs);
  const coordinates = CoordinatesFromInput(inputDate);
  toDraw(coordinates);
  const area = countArea(coordinates);
  insertArea(area);
}

function checkerCells(inputs) {
  if (!inputs.length) return;
  var lastIdx = inputs.length - 1;
  var parentElm = document.querySelector('.input-data');
  if (!parentElm) return;
  if (inputs[lastIdx].value) {
    var inp1 = document.createElement('input');
    inp1.type = 'text';
    inp1.value = '';
    var inp2 = document.createElement('input');
    inp2.type = 'text';
    inp2.value = '';
    parentElm.appendChild(inp1);
    parentElm.appendChild(inp2);
  }
}

function Logger(f) {
  function wrapper() {
    console.log('функции', f.toString().match(/function ([^(]*)\(/)[1]);
    console.log('аргументы', [].slice.call(arguments));
    console.log('результат', f.apply(this, arguments));
    console.log('------------');
    return f.apply(this, arguments);
  }
  return wrapper;
}

getInputData = Logger(getInputData);
function getInputData(node_list) {
  let inputDate = [];

  for (let i=0; i < node_list.length-1; i=i+2) {
    if (node_list[i].value !== '' && node_list[i+1].value !== '') {
      inputDate.push([+node_list[i].value, +node_list[i+1].value]);
    }
  }
  return inputDate;
}

function CoordinatesFromInput(inputData) {
  const pi = Math.PI;
  // начало отчёта
  let coordinate = [[500, 500]];
  inputData.unshift([500, 500]);

  for (let i=1; i < inputData.length; i++) {
    let expression = inputData[i][0] * pi/180;

    let x = Math.sin(expression) * inputData[i][1];
    let y = -(Math.cos(expression) * inputData[i][1]);

    // console.log(`coordinatesFromInput-> x=${x}`);
    // console.log(`coordinatesFromInput-> y=${y}`);

    x += coordinate[i-1][0];
    y += coordinate[i-1][1];

    coordinate.push([x, y]);
  }
  // console.log(`coordinatesFromInput-> ${coordinate}`);
  return coordinate;
}

function drawGrid(ctx) {
  var step = 100;
  ctx.strokeStyle = '#ccc';
  ctx.lineWidth = 1;
  ctx.font = '12px sans-serif';
  ctx.fillStyle = '#666';
  for (var x = 0; x <= 1000; x += step) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 1000);
    ctx.stroke();
    if (x > 0 && x < 1000) {
      ctx.fillText(x, x - 12, 495);
      ctx.fillText(x, x - 12, 995);
    }
  }
  for (var y = 0; y <= 1000; y += step) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(1000, y);
    ctx.stroke();
    if (y > 0 && y < 1000) {
      ctx.fillText(y, 5, y + 4);
      ctx.fillText(y, 505, y + 4);
    }
  }
  ctx.strokeStyle = '#999';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(500, 0);
  ctx.lineTo(500, 1000);
  ctx.moveTo(0, 500);
  ctx.lineTo(1000, 500);
  ctx.stroke();
}

toDraw = Logger(toDraw);
function toDraw(coordinates) {
  let canvas = document.getElementById('c1');
  let ctx = canvas.getContext('2d');

  ctx.clearRect(0, 0, 1000, 1000);
  drawGrid(ctx);
  ctx.strokeStyle = 'red';
  ctx.lineWidth = '5';

  ctx.beginPath();
  ctx.moveTo(coordinates[0][0], coordinates[0][1]);
  for (let i=0; i < coordinates.length; i++) {
    ctx.lineTo(coordinates[i][0], coordinates[i][1]);
  }
  ctx.stroke();
}

countArea = Logger(countArea);
function countArea(coordinates) {
  let multySumm = 0;

  for (let i=1; i < coordinates.length; i++) {
    // console.log(`countArea-> coorx=${coordinates[i][0]}`);
    // console.log(`countArea-> coorx=${coordinates[i][1]}`);

    let x = coordinates[i][0];
    let y = coordinates[i][1];

    x = (coordinates[i-1][0] + x) / 2;
    y = coordinates[i-1][1] - y;
    multySumm += (x * y);

    // console.log(`countArea-> x=${x} y=${y}`);
    // console.log(`countArea-> multy=${multySumm}`);
  }
  let result = Math.abs(multySumm / 10000);
  
  return result.toFixed(2)
}

function insertArea(area) {
  output.innerText = area;
}
