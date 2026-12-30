package com.acme.orders.model;

import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import lombok.Data;
import lombok.Builder;

@Data
@Builder
@Entity
@Table(name = "orders")
public class OrderEntity {
    private String id;
    private String total;
    private String status;
}
