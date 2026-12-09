{
  "format": "solidcraft/81",
  "name": "Untitled",
  "units": "mm",
  "params": [
    {
      "name": "width",
      "expr": "60 mm",
      "unit": "mm",
      "model": false
    },
    {
      "name": "height",
      "expr": "40 mm",
      "unit": "mm",
      "model": false
    },
    {
      "name": "thickness",
      "expr": "10 mm",
      "unit": "mm",
      "model": false
    },
    {
      "name": "hole_d",
      "expr": "12 mm",
      "unit": "mm",
      "model": false
    },
    {
      "name": "d2",
      "expr": "hole_d",
      "unit": "mm",
      "model": true
    }
  ],
  "features": [
    {
      "id": 1,
      "name": "Sketch1",
      "suppressed": false,
      "type": "sketch",
      "plane": {
        "type": "origin",
        "name": "XY"
      },
      "sketch": {
        "points": [
          {
            "id": "origin",
            "pos": [0.0, 0.0],
            "fixed": true
          },
          {
            "id": "p1",
            "pos": [0.0, 0.0],
            "fixed": false
          },
          {
            "id": "p2",
            "pos": [60.0, 0.0],
            "fixed": false
          },
          {
            "id": "p3",
            "pos": [60.0, 40.0],
            "fixed": true,
            "exprs": {
              "x": "width",
              "y": "height"
            }
          },
          {
            "id": "p4",
            "pos": [0.0, 40.0],
            "fixed": false
          }
        ],
        "curves": [
          {
            "id": "l1",
            "type": "line",
            "a": 1,
            "b": 2,
            "construction": false
          },
          {
            "id": "l2",
            "type": "line",
            "a": 2,
            "b": 3,
            "construction": false
          },
          {
            "id": "l3",
            "type": "line",
            "a": 3,
            "b": 4,
            "construction": false
          },
          {
            "id": "l4",
            "type": "line",
            "a": 4,
            "b": 1,
            "construction": false
          }
        ],
        "constraints": [
          {
            "id": "k1",
            "type": "horizontal",
            "l": 0
          },
          {
            "id": "k2",
            "type": "horizontal",
            "l": 2
          },
          {
            "id": "k3",
            "type": "vertical",
            "l": 1
          },
          {
            "id": "k4",
            "type": "vertical",
            "l": 3
          },
          {
            "id": "k5",
            "type": "coincident",
            "p": 0,
            "q": 1
          }
        ],
        "counters": {
          "k": 5,
          "l": 4,
          "p": 4
        }
      }
    },
    {
      "id": 2,
      "name": "Extrude1",
      "suppressed": false,
      "body_names": [
        "Body1"
      ],
      "param_names": [
        "d1"
      ],
      "type": "extrude",
      "sketch": 1,
      "profiles": {
        "type": "all"
      },
      "extent": {
        "distance": "thickness",
        "convention": "total_distance",
        "direction": "positive"
      },
      "operation": "new_body"
    },
    {
      "id": 3,
      "name": "Sketch2",
      "suppressed": false,
      "type": "sketch",
      "plane": {
        "type": "origin",
        "name": "XY"
      },
      "sketch": {
        "points": [
          {
            "id": "origin",
            "pos": [0.0, 0.0],
            "fixed": true
          },
          {
            "id": "p1",
            "pos": [30.0, 20.0],
            "fixed": true,
            "exprs": {
              "x": "width / 2",
              "y": "height / 2"
            }
          }
        ],
        "curves": [
          {
            "id": "c1",
            "type": "circle",
            "c": 1,
            "r": 6.0,
            "construction": false
          }
        ],
        "constraints": [
          {
            "id": "k1",
            "type": "diameter",
            "c": 0,
            "value": 12.0,
            "param": "d2"
          }
        ],
        "counters": {
          "c": 1,
          "k": 1,
          "p": 1
        }
      }
    },
    {
      "id": 4,
      "name": "Extrude2",
      "suppressed": false,
      "param_names": [
        "d3"
      ],
      "type": "extrude",
      "sketch": 3,
      "profiles": {
        "type": "all"
      },
      "extent": {
        "distance": "thickness",
        "convention": "total_distance",
        "direction": "positive"
      },
      "operation": "cut"
    }
  ],
  "next_id": 5,
  "reserved_body_names": [
    "Body1"
  ],
  "next_component_color_index": 0
}